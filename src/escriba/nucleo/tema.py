"""Tema claro ou escuro (ADR 0062).

Sem escolha, o site segue o aparelho. A escolha feita em "Minha conta" fica em um cookie
deste navegador: não vai para o banco nem identifica a pessoa.
"""

COOKIE = "tema"
DURACAO = 365 * 24 * 60 * 60  # um ano
ESCOLHAS = ("claro", "escuro")


def tema_escolhido(request) -> str:
    """ "claro", "escuro" ou "" (automático). Valor desconhecido no cookie vale como automático."""
    valor = getattr(request, "COOKIES", {}).get(COOKIE, "")
    return valor if valor in ESCOLHAS else ""
