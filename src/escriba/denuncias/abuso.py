"""Uso abusivo do canal de denúncia (ADR 0061, ECA Digital, arts. 32 e 33).

Só o administrador abre o caso, sobre uma denúncia, e decide o recurso. A sanção
segue os degraus (advertência, 7 dias, encerramento, contando 12 meses); o abuso
grave pula os degraus. O bloqueio da conta é do módulo contas, que só recebe o
período. A auditoria guarda só ids, e a pessoa é avisada por email e no sininho.
"""

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.urls import reverse
from django.utils import formats, timezone
from django.utils.translation import gettext as _

from escriba.contas import servicos as contas
from escriba.contas.servicos import ErroDeRegra
from escriba.nucleo.servicos import (
    Expurgo,
    TipoAviso,
    TipoEvento,
    anos_antes,
    avisar,
    registrar_evento,
    registrar_expurgo,
)

from . import politicas
from .models import (
    ANOS_DA_REINCIDENCIA,
    ANOS_DE_GUARDA,
    PRAZO_DE_RECURSO,
    TAMANHO_MAXIMO_MOTIVO,
    TAMANHO_MAXIMO_RESPOSTA,
    CasoDeAbuso,
    Criterio,
    Decisao,
    Denuncia,
    Sancao,
    Status,
    Tipo,
)

# Pedidos sobre os dados são direito da pessoa: nunca contam como abuso.
TIPOS_QUE_NAO_CONTAM = (Tipo.ACESSO_AOS_DADOS, Tipo.EXCLUSAO_DA_CONTA)
SANCOES_DO_ABUSO_GRAVE = (Sancao.SUSPENSAO_30, Sancao.ENCERRAMENTO)


def motivo_para_nao_abrir(denuncia) -> str:
    """Por que não se abre caso sobre esta denúncia; vazio se pode."""
    if denuncia.tipo in TIPOS_QUE_NAO_CONTAM:
        return _("Pedidos de acesso ou de exclusão de dados nunca contam como abuso.")
    if CasoDeAbuso.objects.filter(denuncia=denuncia).exists():
        return _("Esta denúncia já tem um caso de abuso.")
    if denuncia.autor is None and not denuncia.email:
        return _("A conta de quem enviou foi excluída.")
    if denuncia.autor is not None and contas.e_administrador(denuncia.autor):
        return _("Uma conta de administrador não recebe sanção.")
    return ""


def casos_que_contam(conta, *, agora=None):
    """Os casos da conta nos últimos 12 meses que não foram anulados."""
    desde = anos_antes(agora or timezone.now(), ANOS_DA_REINCIDENCIA)
    return CasoDeAbuso.objects.filter(conta=conta, criado_em__gte=desde).exclude(
        decisao=Decisao.ANULADA
    )


def sancao_pelos_degraus(conta) -> str:
    """Advertência, 7 dias e encerramento. Sem conta, só há a advertência."""
    if conta is None:
        return Sancao.ADVERTENCIA
    degraus = (Sancao.ADVERTENCIA, Sancao.SUSPENSAO_7, Sancao.ENCERRAMENTO)
    return degraus[min(casos_que_contam(conta).count(), len(degraus) - 1)]


def _texto(texto: str, limite: int, *, codigo: str, vazio: str) -> str:
    texto = (texto or "").strip()
    if not texto:
        raise ErroDeRegra(vazio, codigo=codigo)
    if len(texto) > limite:
        raise ErroDeRegra(
            _("O texto passa de %(limite)s caracteres.") % {"limite": limite},
            codigo="texto_longo",
        )
    return texto


def _checar_admin(admin) -> None:
    if not politicas.pode_tratar(admin):
        raise ErroDeRegra(_("Só o administrador trata as denúncias."), codigo="sem_permissao")


def _aplicar_bloqueio(caso) -> None:
    """Leva ao módulo contas o período em que a conta do caso fica bloqueada."""
    vigencia = caso.vigencia
    if caso.conta is None or vigencia is None:
        contas.remover_bloqueio(caso.pk)
    else:
        contas.definir_bloqueio(caso.pk, caso.conta, *vigencia)


@transaction.atomic
def abrir_caso(
    admin,
    denuncia,
    *,
    criterio: str,
    motivo: str,
    grave: bool = False,
    sancao_grave: str = "",
    indicio_de_crime: bool = False,
) -> CasoDeAbuso:
    _checar_admin(admin)
    denuncia = Denuncia.objects.select_for_update().get(pk=denuncia.pk)
    if impedimento := motivo_para_nao_abrir(denuncia):
        raise ErroDeRegra(impedimento, codigo="caso_nao_permitido")
    if criterio not in Criterio.values:
        raise ErroDeRegra(_("Escolha o critério."), codigo="criterio_invalido")
    motivo = _texto(
        motivo, TAMANHO_MAXIMO_MOTIVO, codigo="motivo_vazio", vazio=_("Escreva o motivo.")
    )
    conta = denuncia.autor
    if conta is not None:
        # Trava a conta para dois casos seguidos não caírem no mesmo degrau.
        type(conta).objects.select_for_update().get(pk=conta.pk)
    if grave and conta is not None:
        if sancao_grave not in SANCOES_DO_ABUSO_GRAVE:
            raise ErroDeRegra(
                _("No abuso grave, escolha a suspensão de 30 dias ou o encerramento."),
                codigo="sancao_grave_invalida",
            )
        sancao = sancao_grave
    else:
        sancao = sancao_pelos_degraus(conta)
    caso = CasoDeAbuso.objects.create(
        denuncia=denuncia,
        protocolo=denuncia.protocolo,
        conta=conta,
        nome="" if conta else denuncia.nome,
        email="" if conta else denuncia.email,
        criterio=criterio,
        motivo=motivo,
        grave=grave,
        indicio_de_crime=indicio_de_crime,
        sancao=sancao,
        aberto_por=admin,
    )
    registrar_evento(TipoEvento.CASO_DE_ABUSO_ABERTO, ator=admin, alvo=caso)
    _aplicar_bloqueio(caso)
    _avisar_abertura(caso)
    return caso


def vincular_recurso(denuncia, protocolo: str) -> bool:
    """Liga o recurso enviado ao caso, se o protocolo e quem envia conferem e o prazo
    de 10 dias não passou. Quem envia não fica sabendo se conferiu: o canal é público.
    Chamada dentro da transação do registro da denúncia."""
    agora = timezone.now()
    caso = (
        CasoDeAbuso.objects.select_for_update(of=("self",))
        .filter(
            protocolo=protocolo,
            decisao="",
            recurso_em__isnull=True,
            criado_em__gt=agora - PRAZO_DE_RECURSO,
        )
        .first()
    )
    if caso is None:
        return False
    if denuncia.autor_id:
        confere = denuncia.autor_id == caso.conta_id
    else:
        confere = bool(caso.email_de_contato) and (
            denuncia.email.lower() == caso.email_de_contato.lower()
        )
    if not confere:
        return False
    caso.recurso = denuncia
    caso.recurso_em = agora
    caso.save(update_fields=["recurso", "recurso_em"])
    _aplicar_bloqueio(caso)
    return True


def recurso_pendente_de(denuncia) -> CasoDeAbuso | None:
    """O caso que espera a decisão deste recurso, se houver."""
    return CasoDeAbuso.objects.filter(recurso=denuncia, decisao="").first()


@transaction.atomic
def decidir_recurso(admin, caso, *, manter: bool, texto: str) -> CasoDeAbuso:
    """Mantém ou anula a sanção. Vale também para o recurso que chegou por outro meio
    (o email do responsável pelo projeto, por exemplo)."""
    _checar_admin(admin)
    texto = _texto(
        texto, TAMANHO_MAXIMO_RESPOSTA, codigo="resposta_vazia", vazio=_("Escreva a resposta.")
    )
    caso = CasoDeAbuso.objects.select_for_update(of=("self",)).get(pk=caso.pk)
    if caso.decisao:
        raise ErroDeRegra(_("O recurso deste caso já foi decidido."), codigo="caso_decidido")
    agora = timezone.now()
    caso.decisao = Decisao.MANTIDA if manter else Decisao.ANULADA
    caso.decisao_texto = texto
    caso.decidido_em = agora
    caso.save(update_fields=["decisao", "decisao_texto", "decidido_em"])
    evento = TipoEvento.RECURSO_NEGADO if manter else TipoEvento.RECURSO_ACEITO
    registrar_evento(evento, ator=admin, alvo=caso)
    _aplicar_bloqueio(caso)
    recurso = caso.recurso
    if recurso is not None and recurso.status != Status.RESPONDIDA:
        recurso.status = Status.RESPONDIDA
        recurso.resposta = f"{caso.get_decisao_display()}. {texto}"[:TAMANHO_MAXIMO_RESPOSTA]
        recurso.respondida_por = admin
        recurso.respondida_em = agora
        recurso.save()
        registrar_evento(TipoEvento.DENUNCIA_RESPONDIDA, ator=admin, alvo=recurso)
    _avisar_decisao(caso)
    return caso


def _data(momento) -> str:
    return formats.date_format(timezone.localtime(momento), "d/m/Y H:i")


def _quando_vale(caso) -> str:
    vigencia = caso.vigencia
    if vigencia is None:
        return ""
    inicio, fim = vigencia
    if fim is None:
        return _("A conta fica bloqueada a partir de %(inicio)s.") % {"inicio": _data(inicio)}
    return _("A conta fica bloqueada de %(inicio)s até %(fim)s.") % {
        "inicio": _data(inicio),
        "fim": _data(fim),
    }


def _avisar(caso, *, aviso: str, assunto: str, corpo: str, chave: str) -> None:
    """Email e, para quem tem conta, o sininho (ADR 0047)."""
    if caso.conta_id:
        avisar([caso.conta_id], TipoAviso.CASO_DE_ABUSO, aviso, chave=chave)
    destino = caso.email_de_contato
    if destino:
        transaction.on_commit(lambda: send_mail(assunto, corpo, None, [destino]))


def _avisar_abertura(caso) -> None:
    valores = {
        "protocolo": caso.protocolo,
        "sancao": caso.get_sancao_display(),
        "criterio": caso.get_criterio_display(),
        "motivo": caso.motivo,
        "vigencia": _quando_vale(caso),
        "prazo": _data(caso.prazo_de_recurso_em),
        "canal": f"{settings.SITE_URL}{reverse('denuncias:nova')}",
    }
    corpo = (
        _(
            "Olá.\n\n"
            "A mensagem de protocolo %(protocolo)s, enviada pelo canal de denúncia e contato "
            "do Escriba, foi considerada um uso abusivo do canal.\n\n"
            "Sanção: %(sancao)s\n"
            "Critério: %(criterio)s\n"
            "Motivo: %(motivo)s\n"
            "%(vigencia)s\n\n"
            "Você pode recorrer até %(prazo)s em %(canal)s, com o assunto “Recurso contra uma "
            "sanção” e o protocolo %(protocolo)s. O recurso é respondido em até 15 dias."
        )
        % valores
    )
    _avisar(
        caso,
        aviso=_("Sanção pelo uso do canal de denúncia (protocolo %(protocolo)s): %(sancao)s.")
        % valores,
        assunto=_("[Escriba] Uso abusivo do canal de denúncia (protocolo %(protocolo)s)") % valores,
        corpo=corpo,
        chave=f"abuso:{caso.pk}",
    )


def _avisar_decisao(caso) -> None:
    valores = {
        "protocolo": caso.protocolo,
        "decisao": caso.get_decisao_display(),
        "texto": caso.decisao_texto,
        "vigencia": _quando_vale(caso),
    }
    _avisar(
        caso,
        aviso=_("Recurso do protocolo %(protocolo)s: %(decisao)s.") % valores,
        assunto=_("[Escriba] Resposta ao seu recurso (protocolo %(protocolo)s)") % valores,
        corpo=_(
            "Olá.\n\nDecidimos o recurso do protocolo %(protocolo)s: %(decisao)s.\n\n"
            "%(texto)s\n\n%(vigencia)s"
        )
        % valores,
        chave=f"abuso-recurso:{caso.pk}",
    )


def casos_enviados(usuario_id: int) -> list[dict]:
    """Os casos de uma conta, para o pedido de acesso aos dados."""
    return [
        {
            "protocolo": caso.protocolo,
            "criterio": caso.criterio,
            "motivo": caso.motivo,
            "sancao": caso.sancao,
            "aberto_em": caso.criado_em.isoformat(),
            "recurso_recebido_em": caso.recurso_em.isoformat() if caso.recurso_em else None,
            "decisao": caso.decisao,
            "resposta_ao_recurso": caso.decisao_texto,
        }
        for caso in CasoDeAbuso.objects.filter(conta_id=usuario_id).order_by("criado_em", "id")
    ]


def excluir_casos_vencidos(*, agora=None, simular: bool = False) -> int:
    """Apaga os casos encerrados há mais de 5 anos: contados da decisão do recurso ou,
    sem ele, do fim do prazo. O bloqueio de uma conta encerrada continua."""
    corte = anos_antes(agora or timezone.now(), ANOS_DE_GUARDA)
    vencidos = CasoDeAbuso.objects.filter(decidido_em__lt=corte) | CasoDeAbuso.objects.filter(
        decisao="", recurso_em__isnull=True, criado_em__lt=corte - PRAZO_DE_RECURSO
    )
    if simular:
        return vencidos.count()
    with transaction.atomic():
        quantidade, _por_tabela = vencidos.delete()
        if quantidade:
            registrar_evento(TipoEvento.CASOS_DE_ABUSO_EXCLUIDOS, dados={"quantidade": quantidade})
        registrar_expurgo(Expurgo.DENUNCIAS)
    return quantidade
