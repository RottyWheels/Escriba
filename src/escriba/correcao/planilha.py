"""Planilha (.xlsx) das notas, para o professor baixar (ADR 0056).

O recorte é o mesmo do painel (ADR 0044): as linhas vêm de `estatisticas.linhas`, então
saem só as correções concluídas das turmas do professor, e só da primeira versão de cada
redação. Saem o nome, a matrícula, as notas e os dados da atividade; o email, o texto da
redação, os marcadores e os comentários não saem.

Nomes de turma e de aluno e temas são digitados por pessoas. Cada um deles é gravado como
célula de texto, nunca como fórmula (injeção de fórmulas em planilhas).
"""

import re
from collections import Counter
from io import BytesIO

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from escriba.nucleo.servicos import TipoEvento, registrar_evento

from . import estatisticas
from .formularios import NOMES_DAS_COMPETENCIAS

TIPO_DE_CONTEUDO = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_FORMATO_DE_DATA = "dd/mm/yyyy hh:mm"
# Começos que um programa de planilha lê como fórmula se o texto for digitado de novo ou
# salvo como CSV.
_COMECOS_DE_FORMULA = ("=", "+", "-", "@", "\t", "\r", "\n", "\uff1d", "\uff0b", "\uff0d", "\uff20")

# Fora do XML 1.0: um só destes num nome deixaria o arquivo ilegível (ADR 0069).
_FORA_DO_XML = re.compile("[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")
# O Excel lê `_xHHHH_` como o caractere de código HHHH; `_x005F_` é o próprio sublinhado.
_ESCAPE_DO_EXCEL = re.compile(r"_(?=x[0-9A-Fa-f]{4}_)")


def _cabecalho() -> list[tuple[str, int]]:
    """(título, largura) de cada coluna, na ordem das linhas."""
    return [
        (_("Turma"), 20),
        (_("Aluno"), 32),
        (_("Matrícula"), 18),
        (_("Atividade"), 45),
        (_("Prazo"), 18),
        (_("Correção concluída em"), 22),
        *((str(rotulo), 18) for rotulo in NOMES_DAS_COMPETENCIAS),
        (_("Nota final"), 12),
    ]


def _local(momento):
    """O Excel não guarda fuso: a data vai no horário do site."""
    return timezone.localtime(momento).replace(tzinfo=None)


def _valores(linha: dict) -> list:
    return [
        linha["turma"],
        linha["aluno"],
        linha["matricula"] or "",
        linha["tema"],
        _local(linha["prazo_em"]),
        _local(linha["concluida_em"]),
        *linha["competencias"],
        linha["final"],
    ]


def _escrever(celula, valor) -> None:
    if not isinstance(valor, str):
        celula.value = valor
        if hasattr(valor, "year"):
            celula.number_format = _FORMATO_DE_DATA
        return
    texto = _FORA_DO_XML.sub("", valor)
    celula.value = _ESCAPE_DO_EXCEL.sub("_x005F_", texto)
    celula.data_type = "s"  # o openpyxl trataria um texto iniciado por "=" como fórmula
    if texto.lstrip(" ").startswith(_COMECOS_DE_FORMULA):
        celula.quotePrefix = True  # continua texto mesmo se a célula for editada


def montar(linhas: list[dict]) -> bytes:
    """O arquivo .xlsx com as linhas, ordenadas por turma, atividade (prazo) e aluno."""
    pasta = Workbook()
    folha = pasta.active
    folha.title = _("Notas")
    for coluna, (titulo, largura) in enumerate(_cabecalho(), 1):
        celula = folha.cell(row=1, column=coluna)
        _escrever(celula, titulo)
        celula.font = Font(bold=True)
        folha.column_dimensions[get_column_letter(coluna)].width = largura
    ordenadas = sorted(
        linhas,
        key=lambda linha: (
            linha["turma"].casefold(),
            linha["turma_id"],
            linha["prazo_em"],
            linha["atividade_id"],
            linha["aluno"].casefold(),
            linha["aluno_id"],
        ),
    )
    for numero, linha in enumerate(ordenadas, 2):
        for coluna, valor in enumerate(_valores(linha), 1):
            _escrever(folha.cell(row=numero, column=coluna), valor)
    folha.freeze_panes = "A2"
    folha.auto_filter.ref = folha.dimensions
    saida = BytesIO()
    pasta.save(saida)
    return saida.getvalue()


def exportar(professor, filtro: estatisticas.Filtro, turmas) -> bytes | None:
    """O arquivo do recorte, registrado na auditoria; `None` se não há nota para exportar.

    Fica um evento por turma que entrou no arquivo, só com ids e a quantidade de linhas.
    """
    linhas = estatisticas.linhas(professor, filtro)
    if not linhas:
        return None
    arquivo = montar(linhas)
    por_turma = Counter(linha["turma_id"] for linha in linhas)
    with transaction.atomic():
        for turma in turmas:
            if turma.pk in por_turma:
                registrar_evento(
                    TipoEvento.NOTAS_EXPORTADAS,
                    ator=professor,
                    alvo=turma,
                    dados={"atividade_id": filtro.atividade, "quantidade": por_turma[turma.pk]},
                )
    return arquivo
