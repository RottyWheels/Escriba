"""Interface pública do módulo contas.

Outros módulos só importam daqui (contrato do import-linter no pyproject.toml).
Os modelos deste módulo são detalhe interno.

As operações que mudam estado ficam aqui, com a regra de negócio e o evento de
auditoria. As views checam a política antes (403) e o escopo (404); os serviços
checam de novo o estado da linha, travada com `select_for_update()`, e levantam
`ErroDeRegra` quando a operação não cabe mais.
"""

import logging
import uuid
from datetime import timedelta

from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core import signing
from django.db import transaction
from django.db.models import Count, F, ProtectedError, Q
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from escriba.nucleo.servicos import (
    Expurgo,
    TipoAviso,
    TipoEvento,
    avisar,
    enviar_email,
    executar_ganchos_exclusao,
    registrar_evento,
    registrar_expurgo,
)

from . import mixins, politicas, trilha
from .models import (
    Bloqueio,
    Campus,
    Perfil,
    Turma,
    VinculoTurma,
    nome_invalido,
    normalizar_codigo,
    normalizar_matricula,
)

Usuario = get_user_model()
logger = logging.getLogger(__name__)

VERSAO_TERMOS = "2026-12"
# Domínio reservado para o endereço das contas excluídas; ninguém o cadastra (ADR 0066).
DOMINIO_ANONIMO = "anonimo.invalid"
# Conta que não confirma o email neste prazo é apagada (ADR 0068).
PRAZO_PARA_CONFIRMAR = timedelta(days=3)


class ErroDeRegra(Exception):
    """A operação não é permitida no estado atual (ADR 0025).

    `mensagem` já vem traduzida (gettext) e é mostrada ao usuário; `codigo` é estável
    e não muda com o idioma, para testes e logs.
    """

    def __init__(self, mensagem, *, codigo: str):
        super().__init__(mensagem)
        self.mensagem = str(mensagem)
        self.codigo = codigo


# ------------------------------------------- interface para os outros módulos
# Perguntas sobre o perfil, sem que o módulo de cima conheça o modelo de usuário.
e_aluno = politicas.e_aluno
e_professor_aprovado = politicas.e_professor_aprovado
e_administrador = politicas.e_administrador
# Base das views dos outros módulos: mesma ordem de checagens (403, depois 404/403).
PoliticaMixin = mixins.PoliticaMixin


def turmas_aprovadas_ids(user):
    """Ids das turmas em que o aluno está aprovado, como consulta (serve de subconsulta).
    Vazia para quem não é aluno; pedido pendente ou recusado não conta (ADR 0020)."""
    if not politicas.e_aluno(user):
        return VinculoTurma.objects.none().values_list("turma_id", flat=True)
    return VinculoTurma.objects.aprovados().filter(aluno=user).values_list("turma_id", flat=True)


def turma_do_envio_id(aluno, turmas_ids) -> int | None:
    """A turma que fica gravada na redação (ADR 0049): entre `turmas_ids` (as da
    atividade), uma em que o aluno está aprovado. Com mais de uma, as ativas vêm
    antes das arquivadas e, depois, a que o aprovou primeiro. Nulo se não há."""
    return (
        turmas_aprovadas_ids(aluno)
        .filter(turma_id__in=turmas_ids)
        .order_by(F("turma__arquivada_em").asc(nulls_first=True), "aprovada_em", "pk")
        .first()
    )


def turmas_do_aluno(user):
    """As turmas em que o aluno está aprovado; vazio para os demais."""
    if not politicas.e_aluno(user):
        return Turma.objects.none()
    return Turma.objects.visiveis_para(user)


def turmas_ativas_do_professor(user):
    """Turmas não arquivadas do professor aprovado; vazio para os demais."""
    if not politicas.e_professor_aprovado(user):
        return Turma.objects.none()
    return Turma.objects.visiveis_para(user).ativas()


def alunos_por_turma(professor) -> dict[int, int]:
    """Quantos alunos aprovados há em cada turma ativa do professor."""
    linhas = (
        VinculoTurma.objects.aprovados()
        .filter(turma__in=turmas_ativas_do_professor(professor))
        .values("turma_id")
        .annotate(total=Count("pk"))
    )
    return {linha["turma_id"]: linha["total"] for linha in linhas}


def turmas_do_professor(user):
    """Todas as turmas do professor aprovado, arquivadas incluídas; vazio para os demais."""
    if not politicas.e_professor_aprovado(user):
        return Turma.objects.none()
    return Turma.objects.visiveis_para(user)


# -------------------------------------------------------------- sessões
def encerrar_sessoes(usuario) -> int:
    """Apaga as sessões abertas do usuário (ADR 0017). Devolve quantas foram apagadas.

    As sessões ficam no banco e não guardam o usuário numa coluna, então é preciso
    abrir cada uma; para o tamanho de um campus isso basta.
    """
    alvo = str(usuario.pk)
    ids = [
        sessao.pk
        for sessao in Session.objects.filter(expire_date__gt=timezone.now()).iterator()
        if sessao.get_decoded().get("_auth_user_id") == alvo
    ]
    Session.objects.filter(pk__in=ids).delete()
    return len(ids)


# ------------------------------------------------- suspensão e encerramento
@transaction.atomic
def definir_bloqueio(referencia: int, conta, inicio, fim) -> None:
    """Grava (ou muda) o período em que a conta fica bloqueada (ADR 0061). Se já vale,
    encerra as sessões; se começa depois, o middleware as encerra na hora certa."""
    Bloqueio.objects.update_or_create(
        referencia=referencia, defaults={"usuario": conta, "inicio": inicio, "fim": fim}
    )
    if bloqueio_vigente(conta):
        encerrar_sessoes(conta)


def remover_bloqueio(referencia: int) -> None:
    Bloqueio.objects.filter(referencia=referencia).delete()


def bloqueio_vigente(usuario):
    """O bloqueio que vale agora, ou None. O sem fim (encerramento) vem primeiro."""
    agora = timezone.now()
    return (
        Bloqueio.objects.filter(usuario_id=usuario.pk, inicio__lte=agora)
        .filter(Q(fim__isnull=True) | Q(fim__gt=agora))
        .order_by(F("fim").desc(nulls_first=True))
        .first()
    )


def contas_sem_mfa() -> dict[str, int]:
    """Quantos professores e administradores ativos ainda não têm o autenticador
    (a consulta periódica do ADR 0017, no painel de situação do ADR 0048)."""
    com_totp = Authenticator.objects.filter(type=Authenticator.Type.TOTP).values("user_id")
    sem = Usuario.objects.filter(is_active=True).exclude(pk__in=com_totp)
    return sem.aggregate(
        professores=Count("pk", filter=Q(perfil=Perfil.PROFESSOR)),
        administradores=Count("pk", filter=Q(perfil=Perfil.ADMINISTRADOR)),
    )


def _travar(usuario):
    return Usuario.objects.select_for_update().get(pk=usuario.pk)


def travar_conta(usuario) -> None:
    """Trava a linha da conta até o fim da transação, para os outros módulos
    contarem o que é dela sem que dois pedidos passem juntos (ADR 0068)."""
    _travar(usuario)


# ------------------------------------------------------------------ campus
def _checar_gestao_de_campus(admin) -> None:
    if not politicas.pode_gerenciar_campus(admin):
        raise ErroDeRegra(_("Só o administrador gerencia os campi."), codigo="sem_permissao")


def _nome_de_campus_livre(nome: str, *, ignorar_pk=None) -> str:
    nome = " ".join(nome.split())
    if not nome:
        raise ErroDeRegra(_("Informe o nome do campus."), codigo="campus_sem_nome")
    repetido = Campus.objects.filter(nome__iexact=nome).exclude(pk=ignorar_pk)
    if repetido.exists():
        raise ErroDeRegra(_("Já existe um campus com este nome."), codigo="campus_repetido")
    return nome


@transaction.atomic
def criar_campus(admin, nome: str) -> Campus:
    _checar_gestao_de_campus(admin)
    campus = Campus.objects.create(nome=_nome_de_campus_livre(nome))
    registrar_evento(TipoEvento.CAMPUS_CRIADO, ator=admin, alvo=campus)
    return campus


@transaction.atomic
def renomear_campus(admin, campus, nome: str) -> Campus:
    _checar_gestao_de_campus(admin)
    campus = Campus.objects.select_for_update().get(pk=campus.pk)
    novo = _nome_de_campus_livre(nome, ignorar_pk=campus.pk)
    if novo != campus.nome:
        campus.nome = novo
        campus.save(update_fields=["nome", "atualizado_em"])
        registrar_evento(TipoEvento.CAMPUS_RENOMEADO, ator=admin, alvo=campus)
    return campus


@transaction.atomic
def excluir_campus(admin, campus) -> None:
    """Só campus sem turmas (nem arquivadas) pode ser excluído (ADR 0048)."""
    _checar_gestao_de_campus(admin)
    campus = Campus.objects.select_for_update().get(pk=campus.pk)
    if campus.turmas.exists():
        raise ErroDeRegra(
            _("O campus tem turmas e não pode ser excluído."), codigo="campus_com_turmas"
        )
    campus_id = campus.pk
    campus.delete()
    # O objeto já saiu do banco; o evento guarda só o id (alvo_tipo vem do modelo).
    campus.pk = campus_id
    registrar_evento(TipoEvento.CAMPUS_EXCLUIDO, ator=admin, alvo=campus)


# ------------------------------------------------- aprovação de professor
@transaction.atomic
def aprovar_professor(admin, professor) -> None:
    professor = _travar(professor)
    if not politicas.pode_decidir_professor(admin, professor):
        raise ErroDeRegra(
            _("Este professor não está aguardando aprovação."), codigo="professor_nao_pendente"
        )
    professor.professor_aprovado_em = timezone.now()
    professor.save(update_fields=["professor_aprovado_em", "atualizado_em"])
    registrar_evento(TipoEvento.PROFESSOR_APROVADO, ator=admin, alvo=professor)
    transaction.on_commit(lambda: _avisar_professor(professor, aprovado=True))


@transaction.atomic
def recusar_professor(admin, professor) -> None:
    """A recusa desativa a conta e encerra as sessões dela (ADR 0017)."""
    professor = _travar(professor)
    if not politicas.pode_decidir_professor(admin, professor):
        raise ErroDeRegra(
            _("Este professor não está aguardando aprovação."), codigo="professor_nao_pendente"
        )
    professor.is_active = False
    professor.save(update_fields=["is_active", "atualizado_em"])
    registrar_evento(TipoEvento.PROFESSOR_RECUSADO, ator=admin, alvo=professor)
    encerrar_sessoes(professor)
    transaction.on_commit(lambda: _avisar_professor(professor, aprovado=False))


def avisar_professor_pendente(professor) -> None:
    """Avisa os administradores ativos de que um professor espera aprovação (ADR 0047)."""
    administradores = Usuario.objects.filter(perfil=Perfil.ADMINISTRADOR, is_active=True)
    avisar(
        administradores,
        TipoAviso.PROFESSOR_PENDENTE,
        _("Há um professor aguardando aprovação."),
        url=reverse("contas:professores_pendentes"),
        chave=f"professor-pendente:{professor.pk}",
    )


def avisar_se_professor_pendente(conta) -> None:
    """Só depois de o email ser confirmado o professor entra na fila (ADR 0069)."""
    pendente = conta.perfil == Perfil.PROFESSOR and conta.professor_aprovado_em is None
    if pendente and conta.is_active and conta.matricula:
        avisar_professor_pendente(conta)


def alunos_do_professor(professor, turmas):
    """Os alunos aprovados, entre `turmas`, nas turmas não arquivadas de que
    `professor` é o professor atual."""
    vinculos = VinculoTurma.objects.aprovados().filter(
        turma__in=turmas, turma__professor=professor, turma__arquivada_em__isnull=True
    )
    return Usuario.objects.filter(pk__in=vinculos.values("aluno_id")).order_by("nome", "pk")


def professor_do_aluno_id(aluno_id: int, turmas) -> int | None:
    """O professor da turma, entre `turmas`, em que o aluno foi aprovado primeiro."""
    return (
        VinculoTurma.objects.aprovados()
        .filter(aluno_id=aluno_id, turma__in=turmas, turma__arquivada_em__isnull=True)
        .order_by("aprovada_em", "pk")
        .values_list("turma__professor_id", flat=True)
        .first()
    )


def professor_da_turma_id(turma_id: int) -> int | None:
    """O id do professor dono da turma, para os outros módulos avisarem sem importar o modelo."""
    return Turma.objects.filter(pk=turma_id).values_list("professor_id", flat=True).first()


def turmas_com_professor(turmas_ids) -> list[dict]:
    """Para os emails dos outros módulos: o nome de cada turma e o contato do professor
    dela. Ficam de fora as turmas de quem não está ativo e aprovado."""
    consulta = Turma.objects.filter(
        pk__in=turmas_ids,
        professor__is_active=True,
        professor__professor_aprovado_em__isnull=False,
    ).order_by("nome", "pk")
    return [
        {
            "turma_id": turma.pk,
            "turma": turma.nome,
            "professor_id": turma.professor_id,
            "email": turma.professor.email,
            "nome": turma.professor.nome,
        }
        for turma in consulta.select_related("professor")
    ]


def _avisar_professor(professor, *, aprovado: bool) -> None:
    """Email com a decisão sobre o cadastro. A decisão já está gravada: se o envio
    falhar, fica no log (só com o id) e a tela do administrador segue normal."""
    if aprovado:
        assunto = _("[Escriba] Seu cadastro de professor foi aprovado")
    else:
        assunto = _("[Escriba] Seu cadastro de professor não foi aprovado")
    try:
        enviar_email(
            "professor_decisao",
            professor.email,
            assunto,
            {
                "nome": professor.nome,
                "aprovado": aprovado,
                "url_entrar": f"{settings.SITE_URL}{reverse('account_login')}",
            },
        )
    except Exception:
        logger.exception("Falha no email da decisão sobre o professor %s", professor.pk)


# ----------------------------------------------------------------- turmas
@transaction.atomic
def arquivar_turma(ator, turma) -> None:
    """Arquiva a turma. Pedidos de entrada ainda pendentes são recusados, porque a
    turma arquivada não recebe alunos; os alunos aprovados continuam nela."""
    turma = Turma.objects.select_for_update().get(pk=turma.pk)
    if turma.arquivada:
        raise ErroDeRegra(_("A turma já está arquivada."), codigo="turma_arquivada")
    turma.arquivada_em = timezone.now()
    turma.save(update_fields=["arquivada_em", "atualizado_em"])
    pendentes = VinculoTurma.objects.pendentes().filter(turma=turma).select_related("aluno")
    for vinculo in pendentes.select_for_update(of=("self",)):
        vinculo.delete()
        registrar_evento(
            TipoEvento.ALUNO_TURMA_RECUSADA,
            ator=ator,
            alvo=vinculo.aluno,
            dados={"turma_id": turma.pk},
        )


@transaction.atomic
def excluir_turma(turma) -> None:
    """Só turma sem nenhum aluno (nem pedido pendente) pode ser apagada; as outras
    são arquivadas."""
    turma = Turma.objects.select_for_update().get(pk=turma.pk)
    if turma.vinculos.exists():
        raise ErroDeRegra(
            _("A turma tem alunos. Arquive a turma em vez de excluir."), codigo="turma_com_alunos"
        )
    try:
        turma.delete()
    except ProtectedError:
        # Redações de alunos que já saíram guardam a turma do envio (ADR 0018).
        raise ErroDeRegra(
            _("A turma tem redações enviadas. Arquive a turma em vez de excluir."),
            codigo="turma_com_redacoes",
        ) from None


# ------------------------------------------------------ entrada na turma
def _criar_pedido(ator, aluno, turma) -> None:
    """Grava o pedido pendente, audita e avisa o professor. `aluno` já está travado."""
    VinculoTurma.objects.create(aluno=aluno, turma=turma)
    registrar_evento(
        TipoEvento.ALUNO_TURMA_SOLICITADA, ator=ator, alvo=aluno, dados={"turma_id": turma.pk}
    )
    avisar(
        [turma.professor_id],
        TipoAviso.ENTRADA_PEDIDA,
        _("Há um pedido de entrada na turma %(turma)s.") % {"turma": turma.nome},
        url=reverse("contas:turma_detalhe", args=[turma.pk]),
    )


@transaction.atomic
def pedir_entrada(aluno, codigo: str) -> Turma:
    """O aluno pede para entrar numa turma pelo código que o professor passou, sem
    sair das que já tem (ADR 0049). A entrada fica pendente até o professor daquela
    turma aprovar (ADR 0020)."""
    aluno = _travar(aluno)
    if not politicas.pode_pedir_turma(aluno):
        raise ErroDeRegra(_("Só aluno pede entrada em turma."), codigo="sem_permissao")
    turma = Turma.objects.ativas().filter(codigo=normalizar_codigo(codigo)).first()
    if turma is None or not politicas.pode_entrar_na_turma(turma):
        raise ErroDeRegra(
            _("Não há turma ativa com esse código. Confira o código com o professor."),
            codigo="codigo_de_turma_invalido",
        )
    vinculo = VinculoTurma.objects.filter(aluno=aluno, turma=turma).first()
    if vinculo is not None:
        if vinculo.pendente:
            raise ErroDeRegra(
                _("Seu pedido para esta turma já está aguardando o professor."),
                codigo="entrada_ja_pedida",
            )
        raise ErroDeRegra(_("Você já está nesta turma."), codigo="aluno_ja_na_turma")
    _criar_pedido(aluno, aluno, turma)
    return turma


def _vinculo_da_turma(professor, turma, aluno) -> VinculoTurma:
    _travar(aluno)
    vinculo = VinculoTurma.objects.filter(aluno=aluno, turma=turma).select_related("aluno").first()
    if vinculo is None or not politicas.pode_decidir_entrada(professor, turma, vinculo):
        raise ErroDeRegra(
            _("Este aluno não pediu entrada nesta turma."), codigo="entrada_inexistente"
        )
    return vinculo


@transaction.atomic
def aprovar_entrada(professor, turma, aluno) -> None:
    vinculo = _vinculo_da_turma(professor, turma, aluno)
    if not vinculo.pendente:
        raise ErroDeRegra(_("A entrada deste aluno já foi aprovada."), codigo="entrada_ja_aprovada")
    if turma.arquivada:
        raise ErroDeRegra(_("A turma está arquivada."), codigo="turma_arquivada")
    vinculo.aprovada_em = timezone.now()
    vinculo.save(update_fields=["aprovada_em"])
    registrar_evento(
        TipoEvento.ALUNO_TURMA_APROVADA,
        ator=professor,
        alvo=vinculo.aluno,
        dados={"turma_id": turma.pk},
    )
    avisar(
        [vinculo.aluno],
        TipoAviso.ENTRADA_APROVADA,
        _("Sua entrada na turma %(turma)s foi aprovada.") % {"turma": turma.nome},
        url=reverse("contas:painel"),
    )


@transaction.atomic
def recusar_entrada(professor, turma, aluno) -> None:
    """A recusa apaga o pedido; o aluno pode pedir de novo."""
    vinculo = _vinculo_da_turma(professor, turma, aluno)
    if not vinculo.pendente:
        raise ErroDeRegra(
            _("A entrada deste aluno já foi aprovada. Use remover."), codigo="entrada_ja_aprovada"
        )
    vinculo.delete()
    registrar_evento(
        TipoEvento.ALUNO_TURMA_RECUSADA,
        ator=professor,
        alvo=vinculo.aluno,
        dados={"turma_id": turma.pk},
    )
    avisar(
        [vinculo.aluno],
        TipoAviso.ENTRADA_RECUSADA,
        _("Sua entrada na turma %(turma)s não foi aprovada.") % {"turma": turma.nome},
        url=reverse("contas:painel"),
    )


@transaction.atomic
def remover_aluno(professor, turma, aluno) -> None:
    """O professor remove um aluno já aprovado da turma (ADR 0017). As outras turmas
    do aluno não mudam."""
    vinculo = _vinculo_da_turma(professor, turma, aluno)
    if vinculo.pendente:
        raise ErroDeRegra(
            _("A entrada deste aluno ainda está pendente. Use recusar."), codigo="entrada_pendente"
        )
    vinculo.delete()
    registrar_evento(
        TipoEvento.ALUNO_TURMA_REMOVIDA,
        ator=professor,
        alvo=vinculo.aluno,
        dados={"turma_id": turma.pk},
    )


def _travar_para_o_admin(admin, aluno):
    aluno = _travar(aluno)
    if not politicas.pode_gerenciar_turmas_de_aluno(admin, aluno):
        raise ErroDeRegra(
            _("Só o administrador muda as turmas de um aluno."), codigo="sem_permissao"
        )
    return aluno


@transaction.atomic
def incluir_aluno_na_turma(admin, aluno, turma) -> None:
    """O administrador põe o aluno em mais uma turma (ADR 0049). A entrada também
    precisa da aprovação do professor dela (ADR 0020)."""
    aluno = _travar_para_o_admin(admin, aluno)
    if turma.arquivada:
        raise ErroDeRegra(_("A turma escolhida está arquivada."), codigo="turma_arquivada")
    if VinculoTurma.objects.filter(aluno=aluno, turma=turma).exists():
        raise ErroDeRegra(_("O aluno já está nesta turma."), codigo="aluno_ja_na_turma")
    _criar_pedido(admin, aluno, turma)


@transaction.atomic
def retirar_aluno_da_turma(admin, aluno, turma) -> None:
    """O administrador tira o aluno de uma turma, aprovado ou pendente (ADR 0049)."""
    aluno = _travar_para_o_admin(admin, aluno)
    apagados, _detalhe = VinculoTurma.objects.filter(aluno=aluno, turma=turma).delete()
    if not apagados:
        raise ErroDeRegra(_("O aluno não está nesta turma."), codigo="entrada_inexistente")
    registrar_evento(
        TipoEvento.ALUNO_TURMA_REMOVIDA, ator=admin, alvo=aluno, dados={"turma_id": turma.pk}
    )


# -------------------------------------------------------------------- MFA
@transaction.atomic
def redefinir_mfa(admin, conta) -> None:
    """O administrador apaga o segundo fator de quem o perdeu (ADR 0017 e 0048).

    Saem o TOTP e os códigos de recuperação (o allauth reaproveitaria os antigos na
    ativação seguinte) e as sessões abertas da conta. Professor e administrador têm
    de ativar o MFA de novo no próximo login.
    """
    conta = _travar(conta)
    if not politicas.pode_redefinir_mfa(admin, conta):
        raise ErroDeRegra(
            _("Só outro administrador redefine a verificação em duas etapas desta conta."),
            codigo="sem_permissao",
        )
    _apagar_mfa(conta, ator=admin)


@transaction.atomic
def recuperar_mfa_de_administrador(conta) -> None:
    """Redefinição do MFA pelo servidor (ADR 0048), para o único administrador que
    perdeu o autenticador e os códigos: na tela, ninguém redefine o próprio MFA.

    Não há ator na auditoria, porque quem roda o comando não está logado no Escriba.
    """
    conta = _travar(conta)
    if conta.perfil != Perfil.ADMINISTRADOR or not conta.is_active:
        raise ErroDeRegra(
            _("A recuperação pelo servidor vale só para um administrador ativo."),
            codigo="sem_permissao",
        )
    _apagar_mfa(conta, ator=None)


def _apagar_mfa(conta, *, ator) -> None:
    autenticadores = Authenticator.objects.filter(user=conta)
    ids_por_tipo = dict(autenticadores.values_list("type", "pk"))
    if not ids_por_tipo:
        raise ErroDeRegra(
            _("Esta conta não tem verificação em duas etapas para redefinir."), codigo="sem_mfa"
        )
    registrar_evento(
        TipoEvento.MFA_DESATIVADO,
        ator=ator,
        alvo=conta,
        dados={"autenticador_id": ids_por_tipo.get(Authenticator.Type.TOTP)},
    )
    autenticadores.delete()
    encerrar_sessoes(conta)
    transaction.on_commit(lambda: _avisar_mfa_redefinido(conta))


def _avisar_mfa_redefinido(conta) -> None:
    """Email para a pessoa perceber uma redefinição que não pediu. A redefinição já
    está gravada: se o envio falhar, fica no log (só com o id)."""
    try:
        enviar_email(
            "mfa_redefinido",
            conta.email,
            _("[Escriba] Sua verificação em duas etapas foi redefinida"),
            {
                "nome": conta.nome,
                "obrigatorio": conta.perfil != Perfil.ALUNO,
                "url_entrar": f"{settings.SITE_URL}{reverse('account_login')}",
            },
        )
    except Exception:
        logger.exception("Falha no email da redefinição de MFA da conta %s", conta.pk)


# ------------------------------------------------------------------ email
def email_verificado(conta) -> bool:
    return EmailAddress.objects.filter(
        user=conta, email__iexact=conta.email, verified=True
    ).exists()


@transaction.atomic
def verificar_email(admin, conta) -> None:
    """O administrador marca o email da conta como verificado, quando a confirmação
    não chega à pessoa (ADR 0048). Vale só para o email do cadastro: não troca nem
    apaga endereço."""
    conta = _travar(conta)
    if not politicas.pode_verificar_email(admin, conta):
        raise ErroDeRegra(
            _("Só o administrador verifica o email de outra conta."), codigo="sem_permissao"
        )
    if email_verificado(conta):
        raise ErroDeRegra(_("Este email já está verificado."), codigo="email_ja_verificado")
    de_outra_conta = EmailAddress.objects.filter(email__iexact=conta.email, verified=True)
    if de_outra_conta.exclude(user=conta).exists():
        raise ErroDeRegra(
            _("Este email já está verificado em outra conta."), codigo="email_em_outra_conta"
        )
    endereco = EmailAddress.objects.filter(user=conta, email__iexact=conta.email).first()
    if endereco is None:
        endereco = EmailAddress(user=conta, email=conta.email)
    endereco.verified = True
    if not EmailAddress.objects.filter(user=conta, primary=True).exists():
        endereco.primary = True
    endereco.save()
    registrar_evento(TipoEvento.EMAIL_VERIFICADO, ator=admin, alvo=conta)
    avisar_se_professor_pendente(conta)


# --------------------------------------------------- exclusão de conta (LGPD)
@transaction.atomic
def excluir_conta(usuario) -> None:
    """Exclusão imediata e auditada (ADR 0018).

    Aluno: os ganchos dos outros módulos apagam o que é dele, e a conta é apagada.
    Professor: a conta é anonimizada; turmas, atividades e correções ficam com o
    autor anonimizado, e as turmas são arquivadas.
    """
    usuario = _travar(usuario)
    if not politicas.pode_excluir_a_propria_conta(usuario):
        raise ErroDeRegra(
            _("Esta conta não pode ser excluída por aqui."), codigo="exclusao_nao_permitida"
        )
    _apagar_conta(usuario, ator=usuario)


def _apagar_conta(usuario, *, ator) -> None:
    registrar_evento(TipoEvento.CONTA_EXCLUIDA, ator=ator, alvo=usuario)
    encerrar_sessoes(usuario)
    if usuario.perfil == Perfil.ALUNO:
        executar_ganchos_exclusao(usuario.pk)
        usuario.delete()
        return
    for turma in Turma.objects.ativas().filter(professor=usuario):
        arquivar_turma(ator, turma)
    _anonimizar(usuario)


def _anonimizar(usuario) -> None:
    # Dados do allauth (emails, autenticadores do MFA) caem junto com a relação.
    for relacao in ("emailaddress_set", "authenticator_set"):
        gerente = getattr(usuario, relacao, None)
        if gerente is not None:
            gerente.all().delete()
    # O trecho aleatório impede que alguém cadastre antes o endereço que a conta vai ter.
    usuario.email = f"anonimo-{usuario.pk}-{uuid.uuid4().hex[:12]}@{DOMINIO_ANONIMO}"
    usuario.nome = "Conta excluída"
    usuario.matricula = None
    usuario.is_active = False
    usuario.set_unusable_password()
    usuario.save()


# ------------------------------------- contas sem email confirmado (ADR 0068)
def _nao_confirmadas():
    """Alunos e professores criados há mais tempo que o prazo, que nunca entraram
    e não confirmaram nenhum email. Contas excluídas (anonimizadas) e bloqueadas ficam."""
    return (
        Usuario.objects.filter(
            perfil__in=[Perfil.ALUNO, Perfil.PROFESSOR],
            last_login__isnull=True,
            criado_em__lt=timezone.now() - PRAZO_PARA_CONFIRMAR,
        )
        .exclude(email__endswith=f"@{DOMINIO_ANONIMO}")
        .exclude(pk__in=EmailAddress.objects.filter(verified=True).values("user_id"))
        .exclude(pk__in=Bloqueio.objects.values("usuario_id"))
    )


def _apagar_nao_confirmada(pk: int) -> bool:
    """Apaga uma conta, conferindo de novo com as linhas travadas: a pessoa pode ter
    confirmado o email no meio do caminho. Conta com algo que não pode sumir (uma
    turma, por exemplo) fica."""
    try:
        with transaction.atomic():
            usuario = Usuario.objects.select_for_update().filter(pk=pk).first()
            enderecos = list(EmailAddress.objects.select_for_update().filter(user_id=pk))
            if (
                usuario is None
                or any(endereco.verified for endereco in enderecos)
                or not _nao_confirmadas().filter(pk=pk).exists()
            ):
                return False
            registrar_evento(TipoEvento.CONTA_EXCLUIDA, alvo=usuario)
            if usuario.perfil == Perfil.ALUNO:
                executar_ganchos_exclusao(usuario.pk)
            usuario.delete()
    except ProtectedError:
        logger.warning("Conta não confirmada %s não pôde ser apagada", pk)
        return False
    return True


def expurgar_contas_nao_confirmadas(*, simular: bool = False) -> int:
    """Apaga as contas que não confirmaram o email no prazo. Devolve quantas foram
    (ou seriam) apagadas."""
    ids = list(_nao_confirmadas().values_list("pk", flat=True))
    if simular:
        return len(ids)
    quantidade = sum(_apagar_nao_confirmada(pk) for pk in ids)
    registrar_expurgo(Expurgo.CONTAS)
    return quantidade


def liberar_cadastro_vencido(*, email: str = "", matricula: str = "") -> None:
    """No cadastro, apaga na hora a conta vencida e não confirmada que prende o email
    ou a matrícula informados, sem esperar o comando agendado."""
    filtro = Q(pk__in=[])
    if email:
        filtro |= Q(email=email.strip().lower())
    if matricula:
        filtro |= Q(matricula=matricula)
    for pk in _nao_confirmadas().filter(filtro).values_list("pk", flat=True):
        _apagar_nao_confirmada(pk)


# Matrícula repetida no cadastro: a conta nasce sem matrícula e sem como confirmar o
# email. Na tela e no login ela se comporta como um cadastro aceito (ADR 0068).
_SAL_DO_DESCARTE = "escriba.contas.descartar-cadastro"


def cadastro_sem_matricula(usuario) -> bool:
    return (
        usuario.perfil in (Perfil.ALUNO, Perfil.PROFESSOR)
        and usuario.matricula is None
        and usuario.last_login is None
        and not EmailAddress.objects.filter(user=usuario, verified=True).exists()
    )


def avisar_matricula_em_uso(usuario) -> None:
    """Explica por email por que o cadastro não valeu, com o link para descartá-lo."""
    token = signing.dumps(usuario.pk, salt=_SAL_DO_DESCARTE)
    enviar_email(
        "matricula_em_uso",
        usuario.email,
        _("[Escriba] Não foi possível criar a conta"),
        {
            "email": usuario.email,
            "url_descartar": settings.SITE_URL + reverse("contas:descartar_cadastro", args=[token]),
            "url_contato": f"{settings.SITE_URL}{reverse('denuncias:nova')}",
        },
    )


def cadastro_para_descartar(token: str):
    """A conta do link do aviso, ou None se o link não vale mais."""
    try:
        pk = signing.loads(token, salt=_SAL_DO_DESCARTE, max_age=PRAZO_PARA_CONFIRMAR)
    except signing.BadSignature:
        return None
    usuario = Usuario.objects.filter(pk=pk, is_active=True).first()
    if usuario is None or not cadastro_sem_matricula(usuario):
        return None
    return usuario


@transaction.atomic
def descartar_cadastro(token: str) -> bool:
    """Apaga o cadastro que ficou sem matrícula, para a pessoa refazer com o número certo."""
    usuario = cadastro_para_descartar(token)
    if usuario is None:
        return False
    usuario = _travar(usuario)
    registrar_evento(TipoEvento.CONTA_EXCLUIDA, alvo=usuario)
    if usuario.perfil == Perfil.ALUNO:
        executar_ganchos_exclusao(usuario.pk)
    usuario.delete()
    return True


# ------------------------------------- pedidos de acesso e exclusão (RF36)
def conta_para_atendimento(admin, pk: int):
    """A conta de aluno ou professor que o administrador pode atender; None se não há."""
    conta = Usuario.objects.visiveis_para(admin).filter(pk=pk).first()
    if conta is None or not politicas.pode_atender_pedido(admin, conta):
        return None
    return conta


def buscar_conta(admin, termo: str):
    """Pelo email ou pela matrícula (SIAPE) exatos: quem atende já sabe qual é a conta."""
    contas = Usuario.objects.visiveis_para(admin)
    # O email vem primeiro: a matrícula de uma conta pode ser igual ao email de outra.
    conta = contas.filter(email__iexact=termo.strip()).first()
    if conta is None and (matricula := normalizar_matricula(termo)):
        conta = contas.filter(matricula=matricula).first()
    if conta is None or not politicas.pode_atender_pedido(admin, conta):
        return None
    return conta


def registrar_consulta_de_conta(admin, conta) -> None:
    """Para as telas de outros módulos que mostram o cadastro de uma conta (ADR 0067)."""
    trilha.registrar_consulta_de_conta(admin, conta)


def dados_da_conta(usuario) -> dict:
    """Os dados de cadastro e de turma de uma pessoa, para o pedido de acesso."""

    def quando(valor):
        return valor.isoformat() if valor else None

    dados = {
        "cadastro": {
            "nome": usuario.nome,
            "email": usuario.email,
            "perfil": usuario.perfil,
            "matricula_ou_siape": usuario.matricula,
            "conta_ativa": usuario.is_active,
            "criado_em": quando(usuario.criado_em),
            "aceitou_os_termos_em": quando(usuario.aceitou_termos_em),
            "versao_dos_termos": usuario.versao_termos,
        }
    }
    if usuario.perfil == Perfil.ALUNO:
        dados["turmas"] = [
            {"nome": v.turma.nome, "entrada_aprovada_em": quando(v.aprovada_em)}
            for v in VinculoTurma.objects.filter(aluno=usuario)
            .select_related("turma")
            .order_by("criado_em", "pk")
        ]
    else:
        dados["professor_aprovado_em"] = quando(usuario.professor_aprovado_em)
        dados["turmas"] = [
            {"nome": turma.nome, "arquivada_em": quando(turma.arquivada_em)}
            for turma in Turma.objects.filter(professor=usuario).order_by("criado_em")
        ]
    return dados


@transaction.atomic
def excluir_conta_a_pedido(admin, usuario) -> None:
    """A mesma exclusão de `excluir_conta`, feita pelo administrador a pedido da pessoa
    ou do responsável. Vale também para a conta desativada."""
    usuario = _travar(usuario)
    if not politicas.pode_atender_pedido(admin, usuario):
        raise ErroDeRegra(
            _("Esta conta não pode ser excluída por aqui."), codigo="exclusao_nao_permitida"
        )
    _apagar_conta(usuario, ator=admin)


@transaction.atomic
def corrigir_dados_da_conta(admin, usuario, *, nome: str, matricula: str) -> bool:
    """Corrige o nome e a matrícula (SIAPE) de uma conta, a pedido da pessoa (LGPD,
    art. 18, III; ADR 0030). O email muda pela própria pessoa, com verificação.
    Devolve se algo mudou; a auditoria guarda só quais campos, sem os valores."""
    usuario = _travar(usuario)
    if not politicas.pode_atender_pedido(admin, usuario):
        raise ErroDeRegra(
            _("Esta conta não pode ser corrigida por aqui."), codigo="correcao_nao_permitida"
        )
    nome = " ".join(nome.split())
    matricula = normalizar_matricula(matricula)
    if not nome:
        raise ErroDeRegra(_("Informe o nome."), codigo="sem_nome")
    if not matricula:
        raise ErroDeRegra(_("Informe a matrícula ou o SIAPE."), codigo="sem_matricula")
    if "@" in matricula and matricula != usuario.matricula:
        raise ErroDeRegra(_("A matrícula ou o SIAPE não pode ter @."), codigo="matricula_invalida")
    if nome != usuario.nome and nome_invalido(nome):
        raise ErroDeRegra(
            _("O nome não pode começar com =, +, - ou @ nem ter caracteres de controle."),
            codigo="nome_invalido",
        )
    if Usuario.objects.filter(matricula=matricula).exclude(pk=usuario.pk).exists():
        raise ErroDeRegra(_("Já existe uma conta com esta matrícula."), codigo="matricula_em_uso")
    mudou_nome, mudou_matricula = nome != usuario.nome, matricula != usuario.matricula
    if not (mudou_nome or mudou_matricula):
        return False
    usuario.nome, usuario.matricula = nome, matricula
    usuario.save(update_fields=["nome", "matricula", "atualizado_em"])
    registrar_evento(
        TipoEvento.DADOS_CORRIGIDOS,
        ator=admin,
        alvo=usuario,
        dados={"nome": int(mudou_nome), "matricula": int(mudou_matricula)},
    )
    return True


# ------------------------------------------------------- administradores
@transaction.atomic
def criar_administrador(email: str, nome: str, senha: str):
    """Cria um administrador com email já verificado. O sistema começa vazio, e este
    é o único jeito de criar o perfil (o cadastro só oferece aluno e professor).
    O MFA é exigido no primeiro login, pelo middleware."""
    admin = Usuario.objects.create_superuser(email, senha, nome=nome)
    EmailAddress.objects.create(user=admin, email=admin.email, verified=True, primary=True)
    registrar_evento(TipoEvento.ADMINISTRADOR_CRIADO, alvo=admin)
    return admin


# ------------------------------------------------- atalhos só para dados de teste
def criar_turma_de_teste(professor, nome: str) -> Turma:
    """Turma do professor no "Campus de teste", criada se ainda não existir.

    Só para o comando `popular_dev` no ambiente de teste online; a tela usa o formulário.
    """
    turma = Turma.objects.filter(professor=professor, nome=nome).first()
    if turma is None:
        campus, _criado = Campus.objects.get_or_create(nome="Campus de teste")
        turma = Turma.objects.create(nome=nome, campus=campus, professor=professor)
    return turma


def aprovar_professor_de_teste(professor) -> None:
    """Aprova o professor sem administrador e sem o email de aviso (só para dados de teste)."""
    if professor.professor_pendente:
        professor.professor_aprovado_em = timezone.now()
        professor.save(update_fields=["professor_aprovado_em", "atualizado_em"])
