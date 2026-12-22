"""Comparação entre duas versões de uma redação (ADR 0051). Funções puras."""

import re
from difflib import SequenceMatcher

from .formularios import NOMES_DAS_COMPETENCIAS


def diferencas(antes: str, depois: str) -> list[tuple[str, str]]:
    """O texto novo, palavra por palavra, em trechos ("igual" | "removido" | "inserido")."""
    a, b = (re.findall(r"\s+|\S+", texto) for texto in (antes, depois))
    trechos = []
    comparador = SequenceMatcher(None, a, b, autojunk=False)
    for operacao, i1, i2, j1, j2 in comparador.get_opcodes():
        if operacao == "equal":
            trechos.append(("igual", "".join(a[i1:i2])))
            continue
        if i2 > i1:
            trechos.append(("removido", "".join(a[i1:i2])))
        if j2 > j1:
            trechos.append(("inserido", "".join(b[j1:j2])))
    return trechos


def notas_lado_a_lado(antes, depois) -> list[dict]:
    """Uma linha por competência e a nota final. `antes` e `depois` são correções que
    quem pede pode ver, ou `None`."""
    pares = zip(
        NOMES_DAS_COMPETENCIAS,
        antes.notas() if antes else [None] * len(NOMES_DAS_COMPETENCIAS),
        depois.notas() if depois else [None] * len(NOMES_DAS_COMPETENCIAS),
        strict=True,
    )
    linhas = [_linha(rotulo, a, b) for rotulo, a, b in pares]
    final = _linha(None, antes and antes.nota_final, depois and depois.nota_final)
    return [*linhas, final]


def _linha(rotulo, antes: int | None, depois: int | None) -> dict:
    variacao = sinal = None
    if antes is not None and depois is not None:
        variacao = depois - antes
        sinal = "subiu" if variacao > 0 else "caiu" if variacao < 0 else "estavel"
    return {
        "rotulo": rotulo,
        "antes": antes,
        "depois": depois,
        "variacao": variacao,
        "sinal": sinal,
    }
