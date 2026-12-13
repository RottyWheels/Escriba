"""Acha nos templates o texto para o usuário que está fora do {% translate %} (ADR 0025).

Usado pelo teste de varredura (test_i18n.py). Lê o template com o lexer do Django e
percorre o HTML guardando o estado (dentro de uma tag, de um atributo, de um
<script>), para achar:

- trechos de texto entre as tags, com as {{ variáveis }} que estão no meio deles;
- atributos lidos pelo usuário ou pelo leitor de tela (alt, title, aria-label...);
- parâmetros de texto dos {% include %} e {% with %} (texto=, titulo=, rotulo=...);
- textos em |default:"...".

O que já está dentro de {% translate %}, {% blocktranslate %} ou _("...") não conta.
"""

import re
from dataclasses import dataclass, field

from django.template.base import DebugLexer, TokenType

ATRIBUTOS = {"alt", "title", "aria-label", "aria-description", "placeholder"}
PARAMETROS = {
    "texto",
    "titulo",
    "rotulo",
    "descricao",
    "botao",
    "acao_texto",
    "status_texto",
    "meta",
    "tema",
}
SEM_TRADUCAO = {"script", "style"}
LETRA = re.compile(r"[^\W\d_]")
PARAMETRO = re.compile(r"\b(\w+)=\"([^\"]*)\"")
DEFAULT = re.compile(r"\|(default|default_if_none):\"([^\"]*)\"")


@dataclass
class Achado:
    tipo: str  # "texto", "atributo", "parametro" ou "default"
    inicio: int
    fim: int
    texto: str
    variaveis: list = field(default_factory=list)  # (inicio, fim, expressão) no texto


def _tem_letra(texto: str) -> bool:
    return bool(LETRA.search(texto))


def varrer(fonte: str) -> list[Achado]:
    achados: list[Achado] = []
    tokens = DebugLexer(fonte).tokenize()
    em_tag = False  # entre "<" e ">"
    aspas = ""  # aspas do atributo aberto, se houver
    atributo = ""  # nome do atributo cujo valor está aberto
    valor_inicio = -1
    valor_puro = True  # o valor do atributo não tem {{ }} nem {% %}
    nome_tag = ""
    lendo_nome = False
    palavra = ""  # nome do atributo sendo lido
    bloco_ignorado = ""  # "script"/"style" enquanto dentro deles
    traducao = 0  # profundidade de {% blocktranslate %}
    ignorando = ""  # dentro de {% comment %} ou {% verbatim %}
    trecho: list = []  # pedaços (inicio, fim, var) do texto corrido atual

    def fechar_trecho():
        nonlocal trecho
        partes = [p for p in trecho if p[2] is None]
        texto = "".join(fonte[a:b] for a, b, _ in partes)
        if trecho and _tem_letra(texto):
            inicio, fim = trecho[0][0], trecho[-1][1]
            while inicio < fim and fonte[inicio].isspace():
                inicio += 1
            while fim > inicio and fonte[fim - 1].isspace():
                fim -= 1
            variaveis = [p for p in trecho if p[2] is not None]
            achados.append(Achado("texto", inicio, fim, fonte[inicio:fim], variaveis))
        trecho = []

    for token in tokens:
        a, b = token.position
        if token.token_type == TokenType.BLOCK:
            conteudo = token.contents
            if conteudo in {"comment", "verbatim"} or conteudo.startswith("comment "):
                ignorando = conteudo.split()[0]
                continue
            if ignorando:
                if conteudo == "end" + ignorando:
                    ignorando = ""
                continue
            if not em_tag and not traducao:
                fechar_trecho()
            if conteudo.startswith(("blocktranslate", "blocktrans ")):
                traducao += 1
            elif conteudo.startswith(("endblocktranslate", "endblocktrans")):
                traducao -= 1
            if conteudo.split(maxsplit=1)[0] in {"include", "with"}:
                for m in PARAMETRO.finditer(conteudo):
                    if m.group(1) in PARAMETROS and _tem_letra(m.group(2)):
                        deslocamento = fonte.index(conteudo, a)
                        achados.append(
                            Achado(
                                "parametro",
                                deslocamento + m.start(2) - 1,
                                deslocamento + m.end(2) + 1,
                                m.group(2),
                            )
                        )
            if em_tag:
                valor_puro = False
            continue
        if token.token_type == TokenType.VAR:
            if ignorando:
                continue
            for m in DEFAULT.finditer(token.contents):
                if _tem_letra(m.group(2)):
                    deslocamento = fonte.index(token.contents, a)
                    achados.append(
                        Achado(
                            "default",
                            deslocamento + m.start(2) - 1,
                            deslocamento + m.end(2) + 1,
                            m.group(2),
                        )
                    )
            if em_tag:
                valor_puro = False
            elif not traducao and not bloco_ignorado:
                trecho.append((a, b, token.contents))
            continue
        if token.token_type == TokenType.COMMENT:
            if not em_tag and not traducao:
                fechar_trecho()
            continue
        if ignorando:
            continue
        # TEXT: percorre caractere a caractere.
        i = a
        texto_inicio = a
        while i < b:
            c = fonte[i]
            if not em_tag:
                if c == "<" and i + 1 < b and (fonte[i + 1].isalpha() or fonte[i + 1] in "/!"):
                    if not traducao and not bloco_ignorado:
                        if texto_inicio < i:
                            trecho.append((texto_inicio, i, None))
                        fechar_trecho()
                    em_tag, nome_tag, lendo_nome, palavra = True, "", True, ""
                i += 1
                continue
            # dentro de uma tag
            if aspas:
                if c == aspas:
                    if atributo in ATRIBUTOS and valor_puro:
                        valor = fonte[valor_inicio:i]
                        if _tem_letra(valor) and not bloco_ignorado:
                            achados.append(Achado("atributo", valor_inicio, i, valor))
                    aspas, atributo = "", ""
            elif c in "\"'":
                aspas, atributo, valor_inicio, valor_puro = c, palavra.lower(), i + 1, True
            elif c == ">":
                em_tag = False
                nome = nome_tag.lower()
                if nome in SEM_TRADUCAO:
                    bloco_ignorado = nome
                elif nome.lstrip("/") == bloco_ignorado and nome.startswith("/"):
                    bloco_ignorado = ""
                texto_inicio = i + 1
            elif lendo_nome:
                if c.isspace():
                    lendo_nome = False
                else:
                    nome_tag += c
            elif c == "=" or c.isspace():
                pass
            else:
                if fonte[i - 1].isspace() or fonte[i - 1] in "\"'":
                    palavra = ""
                palavra += c
            i += 1
        if not em_tag and not traducao and not bloco_ignorado and texto_inicio < b:
            trecho.append((max(texto_inicio, a), b, None))
    if not traducao:
        fechar_trecho()
    return achados
