"""Interface pública do módulo denuncias.

Outros módulos só importam daqui (contrato do import-linter no pyproject.toml).
Os modelos deste módulo são detalhe interno.

Quem tem conta denuncia identificado pela conta; quem não tem (um responsável, por
exemplo) informa nome e email (ECA Digital, art. 29, §2). Registro e resposta entram
na auditoria, só com ids (ADR 0007 e 0020). A resposta vai por email a quem enviou.
"""

from dataclasses import dataclass

from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from escriba.contas.servicos import ErroDeRegra
from escriba.correcao import servicos as correcao
from escriba.nucleo.servicos import TipoEvento, anos_antes, registrar_evento

from . import politicas
from .models import (
    ANOS_DE_GUARDA,
    TAMANHO_MAXIMO_RESPOSTA,
    TAMANHO_MAXIMO_TEXTO,
    Denuncia,
    Status,
    Tipo,
)

__all__ = [
    "Alvo",
    "Status",
    "Tipo",
    "alvo_da_correcao",
    "analisar",
    "excluir_vencidas",
    "registrar",
    "responder",
]

ALVO_CORRECAO = "correcao.correcao"


@dataclass(frozen=True)
class Alvo:
    """O conteúdo denunciado: tipo, id e uma cópia do texto naquele momento."""

    tipo: str
    id: int
    conteudo: str


def alvo_da_correcao(user, redacao_id: int) -> Alvo | None:
    """A correção da redação, se quem denuncia a vê (o aluno, só depois de concluída)."""
    achado = correcao.conteudo_para_denuncia(user, redacao_id)
    if achado is None:
        return None
    correcao_id, conteudo = achado
    return Alvo(tipo=ALVO_CORRECAO, id=correcao_id, conteudo=conteudo)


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


@transaction.atomic
def registrar(
    autor,
    *,
    tipo: str,
    texto: str,
    nome: str = "",
    email: str = "",
    alvo: Alvo | None = None,
) -> Denuncia:
    """RF36: registra a denúncia ou o pedido. `autor` é None para quem não tem conta."""
    if tipo not in Tipo.values:
        raise ErroDeRegra(_("Escolha o assunto."), codigo="tipo_invalido")
    texto = _texto(
        texto, TAMANHO_MAXIMO_TEXTO, codigo="relato_vazio", vazio=_("Conte o que aconteceu.")
    )
    anonimo = autor is None or not autor.is_authenticated
    if anonimo:
        nome, email = (nome or "").strip(), (email or "").strip()
        if not nome or not email:
            raise ErroDeRegra(
                _("Sem conta, informe seu nome e um email para a resposta."),
                codigo="sem_contato",
            )
        if alvo is not None:
            raise ErroDeRegra(
                _("Entre na sua conta para denunciar um conteúdo do sistema."),
                codigo="alvo_sem_conta",
            )
    denuncia = Denuncia.objects.create(
        tipo=tipo,
        texto=texto,
        autor=None if anonimo else autor,
        nome=nome if anonimo else "",
        email=email if anonimo else "",
        alvo_tipo=alvo.tipo if alvo else "",
        alvo_id=alvo.id if alvo else None,
        conteudo=alvo.conteudo if alvo else "",
    )
    registrar_evento(TipoEvento.DENUNCIA_REGISTRADA, ator=None if anonimo else autor, alvo=denuncia)
    return denuncia


def _travar(admin, denuncia) -> Denuncia:
    if not politicas.pode_tratar(admin):
        raise ErroDeRegra(_("Só o administrador trata as denúncias."), codigo="sem_permissao")
    atual = Denuncia.objects.select_for_update().get(pk=denuncia.pk)
    if atual.status == Status.RESPONDIDA:
        raise ErroDeRegra(_("Esta denúncia já foi respondida."), codigo="denuncia_respondida")
    return atual


@transaction.atomic
def analisar(admin, denuncia) -> Denuncia:
    """Marca a denúncia como em análise, para quem a enviou saber que foi vista."""
    atual = _travar(admin, denuncia)
    atual.status = Status.EM_ANALISE
    atual.save(update_fields=["status", "atualizado_em"])
    return atual


@transaction.atomic
def responder(admin, denuncia, resposta: str) -> Denuncia:
    """Grava a resposta, encerra a denúncia e manda a resposta por email (ADR 0020)."""
    resposta = _texto(
        resposta,
        TAMANHO_MAXIMO_RESPOSTA,
        codigo="resposta_vazia",
        vazio=_("Escreva a resposta."),
    )
    atual = _travar(admin, denuncia)
    atual.status = Status.RESPONDIDA
    atual.resposta = resposta
    atual.respondida_por = admin
    atual.respondida_em = timezone.now()
    atual.save(
        update_fields=["status", "resposta", "respondida_por", "respondida_em", "atualizado_em"]
    )
    registrar_evento(TipoEvento.DENUNCIA_RESPONDIDA, ator=admin, alvo=atual)
    destino = atual.email_de_contato
    if destino:
        transaction.on_commit(lambda: _enviar_resposta(atual, destino))
    return atual


def _enviar_resposta(denuncia, destino: str) -> None:
    assunto = _("[Escriba] Resposta à sua denúncia %(protocolo)s") % {
        "protocolo": denuncia.protocolo
    }
    corpo = _(
        "Olá.\n\n"
        "Respondemos à sua mensagem de protocolo %(protocolo)s, enviada pelo canal de "
        "denúncia e contato do Escriba.\n\n"
        "%(resposta)s\n\n"
        "Se precisar, responda por um novo envio no canal, citando o protocolo."
    ) % {"protocolo": denuncia.protocolo, "resposta": denuncia.resposta}
    send_mail(assunto, corpo, None, [destino])


def excluir_vencidas(*, agora=None, simular: bool = False) -> int:
    """Apaga as denúncias respondidas há mais de 5 anos (ADR 0026).

    As abertas e em análise nunca vencem. A denúncia não tem anexos: o conteúdo
    denunciado é uma cópia em texto, que sai junto. A exclusão fica na auditoria só
    com a quantidade. Com `simular`, só conta. Devolve quantas saíram (ou sairiam).
    """
    corte = anos_antes(agora or timezone.now(), ANOS_DE_GUARDA)
    vencidas = Denuncia.objects.filter(status=Status.RESPONDIDA, respondida_em__lt=corte)
    if simular:
        return vencidas.count()
    with transaction.atomic():
        quantidade, _por_tabela = vencidas.delete()
        if quantidade:
            registrar_evento(TipoEvento.DENUNCIAS_EXCLUIDAS, dados={"quantidade": quantidade})
    return quantidade
