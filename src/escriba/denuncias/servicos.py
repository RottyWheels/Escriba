"""Interface pública do módulo denuncias.

Outros módulos só importam daqui (contrato do import-linter no pyproject.toml).
Os modelos deste módulo são detalhe interno.

Quem tem conta denuncia identificado pela conta; quem não tem (um responsável, por
exemplo) informa nome e email (ECA Digital, art. 29, §2). Registro e resposta entram
na auditoria, só com ids (ADR 0007 e 0020). A resposta vai por email a quem enviou.
"""

import io
import json
import zipfile
from dataclasses import dataclass

from django.core.files.storage import default_storage
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from escriba.atividades import servicos as atividades
from escriba.contas import servicos as contas
from escriba.contas.servicos import ErroDeRegra
from escriba.correcao import servicos as correcao
from escriba.nucleo.servicos import (
    Expurgo,
    TipoEvento,
    anos_antes,
    dados_dos_avisos,
    eventos_sobre,
    registrar_evento,
    registrar_expurgo,
    registrar_indicadores,
)
from escriba.redacoes import servicos as redacoes

from . import abuso, politicas
from .models import (
    ANOS_DE_GUARDA,
    AVISO_ANTES_DO_PRAZO,
    PRAZO_DE_RESPOSTA,
    TAMANHO_MAXIMO_CONTEUDO,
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
    "excluir_conta_a_pedido",
    "excluir_vencidas",
    "exportar_dados",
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
    return Alvo(tipo=ALVO_CORRECAO, id=correcao_id, conteudo=_cortar(conteudo))


def _cortar(conteudo: str) -> str:
    """A cópia tem tamanho máximo: a fila do administrador carrega várias de uma vez."""
    if len(conteudo) <= TAMANHO_MAXIMO_CONTEUDO:
        return conteudo
    aviso = _("\n[cópia cortada: o restante continua na correção]")
    return conteudo[: TAMANHO_MAXIMO_CONTEUDO - len(aviso)] + aviso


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
    protocolo_do_caso: str = "",
) -> Denuncia:
    """RF36: registra a denúncia ou o pedido. `autor` é None para quem não tem conta."""
    if tipo not in Tipo.values:
        raise ErroDeRegra(_("Escolha o assunto."), codigo="tipo_invalido")
    texto = _texto(
        texto, TAMANHO_MAXIMO_TEXTO, codigo="relato_vazio", vazio=_("Conte o que aconteceu.")
    )
    protocolo_do_caso = "".join(protocolo_do_caso.split()).upper()
    if tipo == Tipo.RECURSO and not protocolo_do_caso:
        raise ErroDeRegra(
            _("Informe o protocolo que veio no aviso da sanção."), codigo="sem_protocolo"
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
    if tipo == Tipo.RECURSO:
        abuso.vincular_recurso(denuncia, protocolo_do_caso)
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
    if abuso.recurso_pendente_de(atual):
        raise ErroDeRegra(
            _("Este recurso é respondido na tela do caso de abuso."), codigo="recurso_no_caso"
        )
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
        registrar_expurgo(Expurgo.DENUNCIAS)
    return quantidade


@registrar_indicadores("denuncias")
def indicadores_do_prazo(*, agora=None) -> dict[str, int]:
    """Denúncias sem resposta com o prazo de 15 dias vencido ou perto de vencer (os
    mesmos cortes da fila), para o painel de situação (ADR 0048)."""
    agora = agora or timezone.now()
    abertas = Denuncia.objects.exclude(status=Status.RESPONDIDA)
    limite_vencido = agora - PRAZO_DE_RESPOSTA
    return {
        "abertas": abertas.count(),
        "vencidas": abertas.filter(criado_em__lte=limite_vencido).count(),
        "perto_do_prazo": abertas.filter(
            criado_em__gt=limite_vencido,
            criado_em__lte=limite_vencido + AVISO_ANTES_DO_PRAZO,
        ).count(),
    }


# ------------------------------------- pedidos de acesso e exclusão (RF36)
def _denuncias_enviadas(usuario_id: int) -> list[dict]:
    return [
        {
            "protocolo": denuncia.protocolo,
            "tipo": denuncia.tipo,
            "status": denuncia.status,
            "relato": denuncia.texto,
            "resposta": denuncia.resposta,
            "enviada_em": denuncia.criado_em.isoformat(),
        }
        for denuncia in Denuncia.objects.filter(autor_id=usuario_id).order_by("criado_em", "id")
    ]


@transaction.atomic
def exportar_dados(admin, conta) -> bytes:
    """Um ZIP com `dados.json` e os arquivos da pessoa (LGPD, art. 18, II). Fica na
    auditoria, só com os ids."""
    if contas.conta_para_atendimento(admin, conta.pk) is None:
        raise ErroDeRegra(_("Só o administrador atende pedidos de dados."), codigo="sem_permissao")
    dados = contas.dados_da_conta(conta)
    das_atividades, arquivos = atividades.dados_do_usuario(conta.pk)
    enviadas, pdfs = redacoes.dados_do_usuario(conta.pk)
    for redacao_id, corrigida in correcao.correcoes_do_aluno(conta.pk).items():
        enviadas[redacao_id]["correcao"] = corrigida
    arquivos.update(pdfs)
    dados.update(das_atividades)
    dados["redacoes"] = list(enviadas.values())
    dados["rascunhos"] = redacoes.rascunhos_do_usuario(conta.pk)
    dados["denuncias_e_pedidos"] = _denuncias_enviadas(conta.pk)
    dados["casos_de_abuso"] = abuso.casos_enviados(conta.pk)
    dados["avisos"] = dados_dos_avisos(conta.pk)
    registrar_evento(TipoEvento.DADOS_EXPORTADOS, ator=admin, alvo=conta)
    dados["registros_de_atividade"] = eventos_sobre(
        conta.pk,
        objetos={
            "redacoes.redacao": list(enviadas),
            "denuncias.casodeabuso": list(conta.casos_de_abuso.values_list("pk", flat=True)),
        },
    )
    pacote = io.BytesIO()
    with zipfile.ZipFile(pacote, "w", zipfile.ZIP_DEFLATED) as zipado:
        zipado.writestr("dados.json", json.dumps(dados, ensure_ascii=False, indent=2))
        for nome, guardado in arquivos.items():
            with default_storage.open(guardado, "rb") as arquivo:
                zipado.writestr(nome, arquivo.read())
    return pacote.getvalue()


@transaction.atomic
def excluir_conta_a_pedido(admin, conta) -> None:
    """Exclui a conta e, antes, guarda o contato nas denúncias ainda sem resposta, para
    que a resposta ao pedido chegue depois de a conta sair (ECA Digital, art. 29)."""
    Denuncia.objects.filter(autor_id=conta.pk).exclude(status=Status.RESPONDIDA).update(
        autor=None, nome=conta.nome, email=conta.email
    )
    contas.excluir_conta_a_pedido(admin, conta)
