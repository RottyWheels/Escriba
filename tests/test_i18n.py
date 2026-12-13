"""Varreduras do ADR 0025: o texto para o usuário nasce no backend, passa pelo gettext
e cada erro de regra tem um código estável.

Falham quando aparece:
- um ErroDeRegra sem codigo= ou um ValidationError sem code=;
- um texto literal (ou f-string) mostrado ao usuário sem passar pelo gettext;
- texto fixo num template fora do {% translate %};
- uma frase escrita direto no JavaScript (ela tem de vir do servidor, em data-*).
"""

import ast
import re
from pathlib import Path

import pytest

from .varredura_templates import varrer

RAIZ = Path(__file__).resolve().parent.parent
FONTE = RAIZ / "src" / "escriba"
# Páginas que não são do produto: o catálogo do design system só existe com DEBUG.
TEMPLATES_FORA = {"templates/design/catalogo.html"}
CODIGO = re.compile(r"^[a-z][a-z0-9_]*$")
TEXTO_EM_JS = re.compile(r"([\"'`])(?:(?!\1).)*?[^\W\d_]+ [^\W\d_]+ [^\W\d_]+(?:(?!\1).)*?\1")
MENSAGENS = {"success", "error", "info", "warning", "debug"}
ROTULOS = {"label", "help_text", "verbose_name", "verbose_name_plural", "empty_label"}
SEM_VERBOSE = {"ForeignKey", "OneToOneField", "ManyToManyField"}


def _modulos():
    for arquivo in sorted(FONTE.rglob("*.py")):
        if "migrations" in arquivo.parts or arquivo.name.startswith("_"):
            continue
        yield arquivo, ast.parse(arquivo.read_text(encoding="utf-8"))


def _nome(no) -> str | None:
    if isinstance(no, ast.Attribute):
        return no.attr
    return getattr(no, "id", None)


def _literal(no) -> bool:
    """Texto escrito direto, sem gettext: "..." com letra ou f"..."."""
    if isinstance(no, ast.JoinedStr):
        return True
    return isinstance(no, ast.Constant) and isinstance(no.value, str) and bool(no.value.strip())


def _textos_para_o_usuario(arvore):
    """Os pontos onde o Django mostra o valor ao usuário."""
    for no in ast.walk(arvore):
        if isinstance(no, ast.Call):
            nome = _nome(no.func)
            mensagem = isinstance(no.func, ast.Attribute) and _nome(no.func.value) == "messages"
            if mensagem and nome in MENSAGENS and len(no.args) > 1:
                yield no.args[1]
            if nome in {"ErroDeRegra", "ValidationError", "PermissionDenied"} and no.args:
                yield no.args[0]
            if nome == "add_error" and len(no.args) > 1:
                yield no.args[1]
            campo = isinstance(no.func, ast.Attribute) and _nome(no.func.value) == "models"
            if campo and nome.endswith("Field") and nome not in SEM_VERBOSE and no.args:
                yield no.args[0]
            for chave in no.keywords:
                if chave.arg in ROTULOS:
                    yield chave.value
                if chave.arg == "error_messages" and isinstance(chave.value, ast.Dict):
                    yield from chave.value.values
                if chave.arg == "choices" and isinstance(chave.value, ast.List):
                    for item in chave.value.elts:
                        if isinstance(item, ast.Tuple) and len(item.elts) == 2:
                            yield item.elts[1]
        if isinstance(no, ast.Assign) and any(_nome(alvo) in ROTULOS for alvo in no.targets):
            yield no.value
        escolhas = isinstance(no, ast.ClassDef) and any(
            _nome(base) in {"TextChoices", "IntegerChoices"} for base in no.bases
        )
        if escolhas:
            for item in no.body:
                valor = getattr(item, "value", None)
                if isinstance(valor, ast.Tuple) and len(valor.elts) == 2:
                    yield valor.elts[1]


def test_erro_de_regra_tem_codigo_estavel():
    achados = []
    for arquivo, arvore in _modulos():
        for no in ast.walk(arvore):
            if not (isinstance(no, ast.Call) and _nome(no.func) == "ErroDeRegra"):
                continue
            codigo = next((k.value for k in no.keywords if k.arg == "codigo"), None)
            fixo = isinstance(codigo, ast.Constant) and CODIGO.match(str(codigo.value))
            # Um código variável só vale vindo de uma tabela (ex.: _erro_do_sanitizador).
            if codigo is None or not (fixo or isinstance(codigo, ast.Name)):
                achados.append(f"{arquivo.relative_to(RAIZ)}:{no.lineno}")
    assert achados == [], "ErroDeRegra sem codigo= (snake_case):\n" + "\n".join(achados)


def test_validation_error_tem_code():
    achados = [
        f"{arquivo.relative_to(RAIZ)}:{no.lineno}"
        for arquivo, arvore in _modulos()
        for no in ast.walk(arvore)
        if isinstance(no, ast.Call)
        and _nome(no.func) == "ValidationError"
        and not any(k.arg == "code" for k in no.keywords)
    ]
    assert achados == [], "ValidationError sem code=:\n" + "\n".join(achados)


def test_texto_para_o_usuario_passa_pelo_gettext():
    achados = [
        f"{arquivo.relative_to(RAIZ)}:{no.lineno}: {ast.unparse(no)[:70]}"
        for arquivo, arvore in _modulos()
        for no in _textos_para_o_usuario(arvore)
        if _literal(no)
    ]
    assert achados == [], "Texto sem gettext:\n" + "\n".join(achados)


def _templates():
    for arquivo in sorted(FONTE.rglob("templates/**/*.html")):
        relativo = arquivo.relative_to(FONTE)
        if relativo.as_posix() not in TEMPLATES_FORA:
            yield relativo.as_posix(), arquivo


@pytest.mark.parametrize(("nome", "arquivo"), list(_templates()), ids=lambda v: str(v))
def test_template_sem_texto_fora_do_translate(nome, arquivo):
    fonte = arquivo.read_text(encoding="utf-8")
    achados = [f"{nome}: {a.tipo}: {a.texto[:70]!r}" for a in varrer(fonte)]
    assert achados == [], "Texto fora do {% translate %}:\n" + "\n".join(achados)


def test_varredura_de_template_acha_texto_solto():
    """A própria varredura funciona: acha texto, atributo, parâmetro e |default."""
    fonte = (
        '<p title="Dica solta">Olá, {{ nome }}!</p>'
        '{% include "x.html" with texto="Salvar" %}{{ a|default:"nenhuma" }}'
        '<script>const t = "não conta";</script>{% comment %}nem isto{% endcomment %}'
        '<p>{% translate "Traduzido" %}</p>'
    )
    tipos = [(a.tipo, a.texto) for a in varrer(fonte)]
    assert tipos == [
        ("atributo", "Dica solta"),
        ("texto", "Olá, {{ nome }}!"),
        ("parametro", "Salvar"),
        ("default", "nenhuma"),
    ]


def test_javascript_recebe_as_frases_do_servidor():
    pasta = FONTE / "static" / "js"
    achados = [
        f"{arquivo.relative_to(RAIZ)}:{numero}: {linha.strip()[:70]}"
        for arquivo in sorted(pasta.rglob("*.js"))
        for numero, linha in enumerate(arquivo.read_text(encoding="utf-8").splitlines(), 1)
        if not linha.lstrip().startswith(("//", "*", "/*")) and TEXTO_EM_JS.search(linha)
    ]
    assert achados == [], "Frase escrita no JavaScript:\n" + "\n".join(achados)


def test_varredura_de_python_acha_texto_solto():
    """A própria varredura funciona: acha literal e f-string, e aceita o gettext."""
    fonte = (
        'messages.success(request, "Salvo.")\n'
        'raise ErroDeRegra(f"Passa de {n}.", codigo="longo")\n'
        'campo = forms.CharField(label=_("Nome"), help_text="Dica")\n'
        'raise ValidationError(_("Ok."), code="ok")\n'
    )
    achados = [ast.unparse(no) for no in _textos_para_o_usuario(ast.parse(fonte)) if _literal(no)]
    assert achados == ["'Salvo.'", "f'Passa de {n}.'", "'Dica'"]
