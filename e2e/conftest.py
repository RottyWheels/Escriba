"""Base dos testes ponta a ponta (ADR 0016): servidor, navegador, TOTP e axe-core.

O pytest-django sobe o servidor de teste (`live_server`) numa thread, com o banco
de teste; o Playwright usa a API síncrona, por isso o `DJANGO_ALLOW_ASYNC_UNSAFE`.
Rode com `docker compose --profile e2e run --rm e2e`.
"""

import base64
import hashlib
import hmac
import json
import os
import re
import struct
import time
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

AXE = Path(os.environ.get("AXE_CACHE", Path(__file__).resolve().parent.parent / ".cache" / "axe"))
# WCAG 2.1 níveis A e AA (RNF12).
TAGS_WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]


@pytest.fixture
def browser_context_args(browser_context_args):
    return {**browser_context_args, "locale": "pt-BR", "timezone_id": "America/Sao_Paulo"}


@pytest.fixture
def site(live_server, page: Page):
    """Página do navegador já apontando para o servidor de teste."""
    page.set_default_timeout(10_000)
    expect.set_options(timeout=10_000)
    violacoes = vigiar_csp(page)

    def ir(caminho: str) -> Page:
        page.goto(f"{live_server.url}{caminho}")
        return page

    ir.url = live_server.url
    ir.page = page
    ir.violacoes_de_csp = violacoes
    yield ir
    assert not violacoes, "Violações da CSP:\n" + "\n".join(violacoes)


def vigiar_csp(page: Page) -> list[str]:
    """Junta os avisos que o navegador dá quando a CSP barra alguma coisa (ADR 0017)."""
    violacoes: list[str] = []
    page.on(
        "console",
        lambda m: (
            violacoes.append(f"{page.url}: {m.text}")
            if "Content Security Policy" in m.text
            else None
        ),
    )
    return violacoes


def verificar_acessibilidade(page: Page, tela: str) -> None:
    """Roda o axe-core na página e falha com a lista de violações (WCAG 2.1 AA)."""
    if not page.evaluate("typeof window.axe !== 'undefined'"):
        # Pelo protocolo do navegador, e não por <script>, que a CSP barra.
        page.evaluate((AXE / "axe.min.js").read_text(encoding="utf-8"))
    resultado = page.evaluate(
        "tags => axe.run(document, {runOnly: {type: 'tag', values: tags}})", TAGS_WCAG
    )
    violacoes = [
        {
            "regra": v["id"],
            "impacto": v["impact"],
            "descricao": v["help"],
            "alvos": [n["target"] for n in v["nodes"]][:5],
        }
        for v in resultado["violations"]
    ]
    assert not violacoes, f"axe-core em {tela} ({page.url}):\n" + json.dumps(
        violacoes, ensure_ascii=False, indent=2
    )


# ------------------------------------------------------------------- TOTP
_ultimo_codigo: dict[str, str] = {}
# O servidor só aceita o código do período em que o recebe (MFA_TOTP_TOLERANCE = 0).
_FOLGA_TOTP = 10


def _hotp(segredo: str, contador: int) -> str:
    chave = base64.b32decode(segredo.upper() + "=" * (-len(segredo) % 8))
    resumo = hmac.new(chave, struct.pack(">Q", contador), hashlib.sha1).digest()
    deslocamento = resumo[-1] & 0x0F
    valor = struct.unpack(">I", resumo[deslocamento : deslocamento + 4])[0] & 0x7FFFFFFF
    return f"{valor % 1_000_000:06d}"


def codigo_totp(segredo: str) -> str:
    """Código TOTP de 6 dígitos (RFC 6238, 30 s), como o aplicativo autenticador gera.

    O allauth não aceita o mesmo código duas vezes; se o código atual já foi usado
    neste teste, espera o próximo período. Também espera quando o período está no fim:
    o código venceria entre ser gerado aqui e chegar ao servidor ("Código incorreto").
    """
    while True:
        agora = time.time()
        codigo = _hotp(segredo, int(agora) // 30)
        if 30 - agora % 30 >= _FOLGA_TOTP and _ultimo_codigo.get(segredo) != codigo:
            _ultimo_codigo[segredo] = codigo
            return codigo
        time.sleep(1)


def criar_com_totp(fabrica, **campos):
    """Usuário (com o email verificado) e o segredo TOTP dele, já ativo."""
    from allauth.mfa.models import Authenticator
    from allauth.mfa.totp.internal.auth import generate_totp_secret
    from allauth.mfa.utils import encrypt

    usuario = fabrica(**campos)
    segredo = generate_totp_secret()
    Authenticator.objects.create(
        user=usuario, type=Authenticator.Type.TOTP, data={"secret": encrypt(segredo)}
    )
    return usuario, segredo


def link_do_email(mailoutbox, trecho: str) -> str:
    """Caminho do último link do email mais recente que contém `trecho` (sem o domínio)."""
    import re

    corpo = mailoutbox[-1].body
    links = [u for u in re.findall(r"https?://[^\s]+", corpo) if trecho in u]
    assert links, f"Nenhum link com {trecho!r} no email:\n{corpo}"
    return re.sub(r"^https?://[^/]+", "", links[-1])


def entrar(site, email: str, senha: str, segredo: str | None = None) -> None:
    """Login pela tela, com o código TOTP quando a conta tem MFA."""
    page = site("/contas/login/")
    page.get_by_label("Email").fill(email)
    page.get_by_label("Senha", exact=False).first.fill(senha)
    page.get_by_role("button", name="Entrar").click()
    if segredo:
        page.get_by_label("Código", exact=False).fill(codigo_totp(segredo))
        page.get_by_role("button", name=re.compile("Entrar|Confirmar|Autenticar", re.I)).click()
    # Sem esperar o fim do login, o redirecionamento dele pode passar por cima da próxima visita.
    page.wait_for_url(lambda url: not re.search(r"/contas/(login|2fa/authenticate)/", url))


def sair(site) -> None:
    page = site.page
    page.locator("summary", has_text="Minha conta").click()
    page.get_by_role("button", name="Sair").or_(page.get_by_role("link", name="Sair")).first.click()
    if page.get_by_role("button", name="Sair").count():
        page.get_by_role("button", name="Sair").click()


def pytest_configure(config):
    # O pytest-base-url, que vem com o pytest-playwright, ainda declara fixture de sessão
    # como método; o aviso é dele, não do Escriba.
    config.addinivalue_line(
        "filterwarnings",
        "ignore:Session-scoped fixtures defined as instance methods"
        ":pytest.PytestRemovedIn10Warning",
    )
