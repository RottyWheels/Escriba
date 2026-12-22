"""Interface pública do módulo contas.

Outros módulos só importam daqui (contrato do import-linter no pyproject.toml).
Os modelos deste módulo são detalhe interno.

As operações que mudam estado ficam aqui, com a regra de negócio e o evento de
auditoria. As views checam a política antes (403) e o escopo (404); os serviços
checam de novo o estado da linha, travada com `select_for_update()`, e levantam
`ErroDeRegra` quando a operação não cabe mais.
"""

import logging

from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.db import transaction
from django.db.models import Count, ProtectedError, Q
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from escriba.nucleo.servicos import (
    TipoAviso,
    TipoEvento,
    avisar,
    enviar_email,
    executar_ganchos_exclusao,
    registrar_evento,
)

from . import mixins, politicas
from .models import Campus, Perfil, Turma, normalizar_codigo, normalizar_matricula

Usuario = get_user_model()
logger = logging.getLogger(__name__)

VERSAO_TERMOS = "2026-12"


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


def turma_aprovada_id(user) -> int | None:
    """Id da turma em que o aluno está aprovado; nulo para entrada pendente ou recusada,
    e para quem não é aluno (ADR 0020)."""
    if politicas.e_aluno(user) and user.turma_aprovada_em is not None:
        return user.turma_id
    return None


def turmas_ativas_do_professor(user):
    """Turmas não arquivadas do professor aprovado; vazio para os demais."""
    if not politicas.e_professor_aprovado(user):
        return Turma.objects.none()
    return Turma.objects.visiveis_para(user).ativas()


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


def professor_da_turma_id(turma_id: int) -> int | None:
    """O id do professor dono da turma, para os outros módulos avisarem sem importar o modelo."""
    return Turma.objects.filter(pk=turma_id).values_list("professor_id", flat=True).first()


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
    turma arquivada não recebe alunos; os alunos aprovados ficam e podem pedir
    outra turma (ADR 0018, regra 7)."""
    turma = Turma.objects.select_for_update().get(pk=turma.pk)
    if turma.arquivada:
        raise ErroDeRegra(_("A turma já está arquivada."), codigo="turma_arquivada")
    turma.arquivada_em = timezone.now()
    turma.save(update_fields=["arquivada_em", "atualizado_em"])
    pendentes = Usuario.objects.select_for_update().filter(
        turma=turma, turma_aprovada_em__isnull=True
    )
    for aluno in pendentes:
        _desvincular(aluno)
        registrar_evento(
            TipoEvento.ALUNO_TURMA_RECUSADA, ator=ator, alvo=aluno, dados={"turma_id": turma.pk}
        )


@transaction.atomic
def excluir_turma(turma) -> None:
    """Só turma sem nenhum aluno (nem pedido pendente) pode ser apagada; as outras
    são arquivadas."""
    turma = Turma.objects.select_for_update().get(pk=turma.pk)
    if Usuario.objects.filter(turma=turma).exists():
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
def _desvincular(aluno) -> None:
    aluno.turma = None
    aluno.turma_aprovada_em = None
    aluno.save(update_fields=["turma", "turma_aprovada_em", "atualizado_em"])


@transaction.atomic
def pedir_entrada(aluno, codigo: str) -> Turma:
    """O aluno pede para entrar na turma pelo código que o professor passou.

    A entrada fica pendente até o professor aprovar (ADR 0020). Se o aluno estava
    numa turma arquivada, é uma troca de turma e também gera `aluno_turma_alterada`.
    """
    aluno = _travar(aluno)
    turma_atual = aluno.turma
    if not politicas.pode_pedir_turma(aluno, turma_atual):
        raise ErroDeRegra(
            _("Você já tem uma turma. Só o administrador pode trocar."), codigo="aluno_ja_tem_turma"
        )
    turma = Turma.objects.ativas().filter(codigo=normalizar_codigo(codigo)).first()
    if turma is None or not politicas.pode_entrar_na_turma(turma):
        raise ErroDeRegra(
            _("Nenhuma turma ativa com esse código."), codigo="codigo_de_turma_invalido"
        )
    if turma_atual is not None:
        registrar_evento(
            TipoEvento.ALUNO_TURMA_ALTERADA,
            ator=aluno,
            alvo=aluno,
            dados={"turma_anterior_id": turma_atual.pk, "turma_nova_id": turma.pk},
        )
    aluno.turma = turma
    aluno.turma_aprovada_em = None
    aluno.save(update_fields=["turma", "turma_aprovada_em", "atualizado_em"])
    registrar_evento(
        TipoEvento.ALUNO_TURMA_SOLICITADA, ator=aluno, alvo=aluno, dados={"turma_id": turma.pk}
    )
    avisar(
        [turma.professor_id],
        TipoAviso.ENTRADA_PEDIDA,
        _("Há um pedido de entrada na turma %(turma)s.") % {"turma": turma.nome},
        url=reverse("contas:turma_detalhe", args=[turma.pk]),
    )
    return turma


def _aluno_da_turma(professor, turma, aluno):
    aluno = _travar(aluno)
    if not politicas.pode_decidir_entrada(professor, turma, aluno):
        raise ErroDeRegra(
            _("Este aluno não pediu entrada nesta turma."), codigo="entrada_inexistente"
        )
    return aluno


@transaction.atomic
def aprovar_entrada(professor, turma, aluno) -> None:
    aluno = _aluno_da_turma(professor, turma, aluno)
    if not aluno.entrada_pendente:
        raise ErroDeRegra(_("A entrada deste aluno já foi aprovada."), codigo="entrada_ja_aprovada")
    if turma.arquivada:
        raise ErroDeRegra(_("A turma está arquivada."), codigo="turma_arquivada")
    aluno.turma_aprovada_em = timezone.now()
    aluno.save(update_fields=["turma_aprovada_em", "atualizado_em"])
    registrar_evento(
        TipoEvento.ALUNO_TURMA_APROVADA, ator=professor, alvo=aluno, dados={"turma_id": turma.pk}
    )
    avisar(
        [aluno],
        TipoAviso.ENTRADA_APROVADA,
        _("Sua entrada na turma %(turma)s foi aprovada.") % {"turma": turma.nome},
        url=reverse("contas:painel"),
    )


@transaction.atomic
def recusar_entrada(professor, turma, aluno) -> None:
    """A recusa volta `turma_id` para nulo (ADR 0018); o aluno pode pedir outra turma."""
    aluno = _aluno_da_turma(professor, turma, aluno)
    if not aluno.entrada_pendente:
        raise ErroDeRegra(
            _("A entrada deste aluno já foi aprovada. Use remover."), codigo="entrada_ja_aprovada"
        )
    _desvincular(aluno)
    registrar_evento(
        TipoEvento.ALUNO_TURMA_RECUSADA, ator=professor, alvo=aluno, dados={"turma_id": turma.pk}
    )
    avisar(
        [aluno],
        TipoAviso.ENTRADA_RECUSADA,
        _("Sua entrada na turma %(turma)s não foi aprovada.") % {"turma": turma.nome},
        url=reverse("contas:painel"),
    )


@transaction.atomic
def remover_aluno(professor, turma, aluno) -> None:
    """O professor remove um aluno já aprovado da turma (ADR 0017)."""
    aluno = _aluno_da_turma(professor, turma, aluno)
    if aluno.entrada_pendente:
        raise ErroDeRegra(
            _("A entrada deste aluno ainda está pendente. Use recusar."), codigo="entrada_pendente"
        )
    _desvincular(aluno)
    registrar_evento(
        TipoEvento.ALUNO_TURMA_REMOVIDA, ator=professor, alvo=aluno, dados={"turma_id": turma.pk}
    )


@transaction.atomic
def alterar_turma_do_aluno(admin, aluno, turma_nova) -> None:
    """O administrador muda a turma do aluno a qualquer momento (ADR 0018, regra 7).
    A turma nova também precisa da aprovação do professor dela."""
    aluno = _travar(aluno)
    if not politicas.pode_alterar_turma_de_aluno(admin, aluno):
        raise ErroDeRegra(_("Só o administrador muda a turma de um aluno."), codigo="sem_permissao")
    if turma_nova.arquivada:
        raise ErroDeRegra(_("A turma escolhida está arquivada."), codigo="turma_arquivada")
    if aluno.turma_id == turma_nova.pk:
        raise ErroDeRegra(_("O aluno já está nesta turma."), codigo="aluno_ja_na_turma")
    registrar_evento(
        TipoEvento.ALUNO_TURMA_ALTERADA,
        ator=admin,
        alvo=aluno,
        dados={"turma_anterior_id": aluno.turma_id, "turma_nova_id": turma_nova.pk},
    )
    aluno.turma = turma_nova
    aluno.turma_aprovada_em = None
    aluno.save(update_fields=["turma", "turma_aprovada_em", "atualizado_em"])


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
            _("Só outro administrador redefine o MFA desta conta."), codigo="sem_permissao"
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
        raise ErroDeRegra(_("Esta conta não tem MFA para redefinir."), codigo="sem_mfa")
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


# --------------------------------------------------- exclusão de conta (LGPD)
@transaction.atomic
def excluir_conta(usuario) -> None:
    """Exclusão imediata e auditada (ADR 0018).

    Aluno: os ganchos dos outros módulos apagam o que é dele, e a conta é apagada.
    Professor: a conta é anonimizada; turmas, atividades e correções ficam com o
    autor anonimizado, e as turmas são arquivadas para os alunos poderem trocar.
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
    usuario.email = f"anonimo-{usuario.pk}@anonimo.invalid"
    usuario.nome = "Conta excluída"
    usuario.matricula = None
    usuario.is_active = False
    usuario.set_unusable_password()
    usuario.save()


# ------------------------------------- pedidos de acesso e exclusão (RF36)
def conta_para_atendimento(admin, pk: int):
    """A conta de aluno ou professor que o administrador pode atender; None se não há."""
    conta = Usuario.objects.visiveis_para(admin).filter(pk=pk).first()
    if conta is None or not politicas.pode_atender_pedido(admin, conta):
        return None
    return conta


def buscar_conta(admin, termo: str):
    """Pelo email ou pela matrícula (SIAPE) exatos: quem atende já sabe qual é a conta."""
    filtro = Q(email__iexact=termo.strip())
    if matricula := normalizar_matricula(termo):
        filtro |= Q(matricula=matricula)
    conta = Usuario.objects.visiveis_para(admin).filter(filtro).first()
    if conta is None or not politicas.pode_atender_pedido(admin, conta):
        return None
    return conta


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
        dados["turma"] = usuario.turma and {
            "nome": usuario.turma.nome,
            "entrada_aprovada_em": quando(usuario.turma_aprovada_em),
        }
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
