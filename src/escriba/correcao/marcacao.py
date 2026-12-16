"""Funções puras sobre o texto marcado. Uso interno do módulo.

As posições são code points sobre o texto da redação em NFC (ADR 0018), que é
como o Python indexa `str`. O texto marcado é montado aqui, em pedaços, e o
template escapa cada pedaço (RS05): nenhum HTML vem do banco nem do navegador.
"""

import re
from dataclasses import dataclass, field
from itertools import pairwise


def ocorrencias(texto: str, trecho: str) -> list[tuple[int, int]]:
    """Posições `[inicio, fim)` de todas as ocorrências do trecho como palavra inteira,
    sem diferenciar maiúsculas (RF23)."""
    trecho = trecho.strip()
    if not trecho:
        return []
    padrao = re.compile(rf"(?<!\w){re.escape(trecho)}(?!\w)", re.IGNORECASE)
    return [(achado.start(), achado.end()) for achado in padrao.finditer(texto)]


@dataclass
class Pedaco:
    """Um pedaço do texto e os marcadores que o cobrem; `fecham` são os marcadores
    que terminam no fim dele, com o número exibido ao lado (RNF12)."""

    texto: str
    marcadores: list = field(default_factory=list)
    fecham: list = field(default_factory=list)

    @property
    def comentados(self) -> list:
        """Os marcadores do pedaço que têm comentário, para a dica ao passar o mouse."""
        return [m for m in self.marcadores if m.comentario]

    @property
    def principal(self):
        """O marcador que dá o estilo ao pedaço: o mais interno (o último a começar)."""
        return self.marcadores[-1] if self.marcadores else None


def pedacos(texto: str, marcadores) -> list[Pedaco]:
    """Corta o texto nas bordas dos marcadores. Marcadores podem se sobrepor."""
    marcadores = sorted(
        (m for m in marcadores if m.inicio is not None), key=lambda m: (m.inicio, -m.fim, m.pk)
    )
    bordas = sorted({0, len(texto), *(m.inicio for m in marcadores), *(m.fim for m in marcadores)})
    resultado = []
    for inicio, fim in pairwise(bordas):
        ativos = [m for m in marcadores if m.inicio <= inicio and fim <= m.fim]
        fecham = [m for m in ativos if m.fim == fim]
        resultado.append(Pedaco(texto[inicio:fim], ativos, fecham))
    return resultado


def numerar(marcadores) -> dict[int, int]:
    """Número de cada marcador na ordem de leitura (texto, depois páginas), a partir de 1."""
    return {marcador.pk: numero for numero, marcador in enumerate(marcadores, 1)}
