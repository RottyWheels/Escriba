"""Interface pública do módulo redacoes.

Outros módulos só importam daqui (contrato do import-linter no pyproject.toml).
Os modelos deste módulo são detalhe interno.

O envio (RF15, RF16 e RF31) é validado aqui, com a linha da redação travada por
`select_for_update()`: prazo checado no servidor a cada envio (RN05 e RS01),
uma redação por aluno por atividade (RN06), hora do primeiro envio guardada
(RN07) e nenhum reenvio depois que a correção começa (RS02, reforçado pelo
gatilho da migração 0002).

PDFs (ADR 0017): conferidos e sanitizados em `pdf.py` antes da transação, que
é curta. O arquivo vai para fora da pasta pública com nome UUID. O PDF trocado
ou apagado sai do disco só depois do commit; se a gravação no banco falha, o
arquivo novo é apagado na hora.
"""

import hashlib
import unicodedata
import uuid

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import IntegrityError, transaction
from django.utils import timezone

from escriba.atividades import servicos as atividades
from escriba.contas import servicos as contas
from escriba.contas.servicos import ErroDeRegra
from escriba.nucleo.servicos import TipoEvento, registrar_evento

from . import pdf, politicas
from .models import TAMANHO_MAXIMO_TEXTO, Formato, Redacao, Status

__all__ = [
    "MAXIMO_DE_PAGINAS",
    "TAMANHO_MAXIMO_PDF",
    "TAMANHO_MAXIMO_TEXTO",
    "ErroDeRegra",
    "Status",
    "abrir_pdf",
    "apagar_redacoes_do_aluno",
    "enviar",
    "pode_corrigir",
    "redacoes_visiveis_para",
    "registrar_acesso",
    "registrar_acesso_ao_pdf",
]

TAMANHO_MAXIMO_PDF = pdf.TAMANHO_MAXIMO_PDF
MAXIMO_DE_PAGINAS = pdf.MAXIMO_DE_PAGINAS
PASTA_DOS_PDFS = "redacoes"

pode_corrigir = politicas.pode_corrigir


def redacoes_visiveis_para(user):
    """Escopo das redações (ADR 0017), para o módulo correcao."""
    return Redacao.objects.visiveis_para(user)


# -------------------------------------------------------------------- envio
def _normalizar_texto(texto: str) -> str:
    """Quebras de linha do navegador viram `\\n` e o texto fica em NFC, a forma sobre a
    qual os marcadores contam os caracteres (ADR 0018)."""
    texto = unicodedata.normalize("NFC", texto.replace("\r\n", "\n").replace("\r", "\n")).strip()
    if not texto:
        raise ErroDeRegra("Escreva a redação antes de enviar.")
    if len(texto) > TAMANHO_MAXIMO_TEXTO:
        raise ErroDeRegra(f"A redação passa de {TAMANHO_MAXIMO_TEXTO} caracteres.")
    return texto


def _hash(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def _guardar_pdf(conteudo: bytes) -> str:
    nome = f"{PASTA_DOS_PDFS}/{uuid.uuid4().hex}.pdf"
    return default_storage.save(nome, ContentFile(conteudo))


def _apagar_depois_do_commit(nome: str | None) -> None:
    if nome:
        transaction.on_commit(lambda: default_storage.delete(nome))


def _conteudo(texto: str | None, arquivo) -> dict:
    """Confere o envio (texto OU PDF) e devolve as colunas do conteúdo. O PDF é
    sanitizado aqui, fora da transação, e só a versão limpa é guardada."""
    if (texto is None) == (arquivo is None):
        raise ErroDeRegra("Envie a redação como texto ou como PDF, um dos dois.")
    if texto is not None:
        texto = _normalizar_texto(texto)
        return {
            "formato": Formato.TEXTO,
            "texto": texto,
            "pdf_nome": None,
            "pdf_tamanho": None,
            "pdf_paginas": None,
            "hash_conteudo": _hash(texto.encode()),
        }
    limpo = pdf.sanitizar(pdf.ler_arquivo(arquivo))
    return {
        "formato": Formato.PDF,
        "texto": None,
        "pdf_nome": _guardar_pdf(limpo.conteudo),
        "pdf_tamanho": len(limpo.conteudo),
        "pdf_paginas": limpo.paginas,
        "hash_conteudo": _hash(limpo.conteudo),
    }


def _atividade_do_aluno(aluno, atividade_id: int):
    """A atividade, se ela for da turma em que o aluno está aprovado e já começou."""
    atividade = atividades.atividades_visiveis_para(aluno).filter(pk=atividade_id).first()
    if atividade is None:
        raise ErroDeRegra("Esta atividade não é da sua turma.")
    return atividade


def enviar(aluno, atividade, *, texto: str | None = None, arquivo=None) -> Redacao:
    """Primeiro envio ou edição da redação (RF15, RF16 e RF31).

    Cada envio é texto OU PDF e substitui o anterior; o PDF antigo sai do disco
    depois do commit. A turma é gravada no primeiro envio e não muda depois.
    """
    if not politicas.pode_enviar_redacoes(aluno):
        raise ErroDeRegra("Só aluno aprovado numa turma envia redações.")
    conteudo = _conteudo(texto, arquivo)
    try:
        with transaction.atomic():
            return _gravar(aluno, atividade.pk, conteudo)
    except BaseException:
        if conteudo["pdf_nome"]:
            default_storage.delete(conteudo["pdf_nome"])
        raise


def _gravar(aluno, atividade_id: int, conteudo: dict) -> Redacao:
    atividade = _atividade_do_aluno(aluno, atividade_id)
    agora = timezone.now()
    if not politicas.atividade_aberta(atividade, agora):
        raise ErroDeRegra("O prazo desta atividade terminou. O envio não foi aceito.")
    redacao = _travar(aluno, atividade_id)
    if redacao is None:
        try:
            with transaction.atomic():
                return Redacao.objects.create(
                    aluno=aluno,
                    atividade_id=atividade_id,
                    turma_id=contas.turma_aprovada_id(aluno),
                    primeiro_envio_em=agora,
                    enviado_em=agora,
                    **conteudo,
                )
        except IntegrityError:
            # Outro envio do mesmo aluno criou a linha primeiro: vira edição.
            redacao = _travar(aluno, atividade_id)
    if not redacao.aguardando:
        raise ErroDeRegra("A correção desta redação já começou. Ela não pode mais ser alterada.")
    pdf_antigo = redacao.pdf_nome
    for campo, valor in conteudo.items():
        setattr(redacao, campo, valor)
    redacao.enviado_em = agora
    redacao.save()
    if pdf_antigo != redacao.pdf_nome:
        _apagar_depois_do_commit(pdf_antigo)
    return redacao


def _travar(aluno, atividade_id: int) -> Redacao | None:
    return (
        Redacao.objects.select_for_update().filter(aluno=aluno, atividade_id=atividade_id).first()
    )


# ---------------------------------------------------------------- acesso
def abrir_pdf(redacao: Redacao):
    """Arquivo do PDF, para a view autenticada servir (ADR 0017)."""
    return default_storage.open(redacao.pdf_nome, "rb")


def registrar_acesso(user, redacao: Redacao) -> None:
    """ADR 0007 e 0020: o professor abrir a redação de um aluno fica na trilha."""
    if politicas.e_professor_da_redacao(user, redacao):
        registrar_evento(TipoEvento.REDACAO_ACESSADA, ator=user, alvo=redacao)


def registrar_acesso_ao_pdf(user, redacao: Redacao) -> None:
    """ADR 0017: todo download do PDF fica na trilha, de quem quer que seja."""
    registrar_evento(TipoEvento.REDACAO_PDF_ACESSADO, ator=user, alvo=redacao)


# --------------------------------------------------- exclusão de conta (LGPD)
def apagar_redacoes_do_aluno(usuario_id: int) -> None:
    """Gancho de exclusão (ADR 0018): apaga as redações do aluno, e os PDFs depois do
    commit. A correção e os marcadores caem em cascata."""
    redacoes = Redacao.objects.filter(aluno_id=usuario_id)
    for nome in redacoes.exclude(pdf_nome=None).values_list("pdf_nome", flat=True):
        _apagar_depois_do_commit(nome)
    redacoes.delete()
