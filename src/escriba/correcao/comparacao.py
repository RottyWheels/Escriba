"""Comparação entre duas versões de uma redação (ADR 0051). Funções puras."""

import re
from collections import Counter
from difflib import SequenceMatcher

from .formularios import NOMES_DAS_COMPETENCIAS

# Tetos do destaque (ADR 0066). O custo da comparação cresce com o número de pares de
# palavras iguais entre os dois textos; uma redação comum fica muito abaixo deles.
MAXIMO_DE_PALAVRAS = 4000
MAXIMO_DE_PARES = 200_000


def diferencas(antes: str, depois: str) -> list[tuple[str, str]] | None:
    """O texto novo, palavra por palavra, em trechos ("igual" | "removido" | "inserido").
    `None` se os textos passam dos tetos e o destaque não é feito."""
    # Cada pedaço é uma palavra com o espaço que vem depois; compara-se só a palavra.
    a, b = (re.findall(r"^\s+|\S+\s*", texto) for texto in (antes, depois))
    palavras_a, palavras_b = ([pedaco.strip() for pedaco in lado] for lado in (a, b))
    if max(len(a), len(b)) > MAXIMO_DE_PALAVRAS:
        return None
    contagem = Counter(palavras_b)
    if sum(contagem[palavra] for palavra in palavras_a) > MAXIMO_DE_PARES:
        return None
    trechos = []
    comparador = SequenceMatcher(None, palavras_a, palavras_b, autojunk=False)
    for operacao, i1, i2, j1, j2 in comparador.get_opcodes():
        if operacao == "equal":
            trechos.append(("igual", "".join(b[j1:j2])))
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
