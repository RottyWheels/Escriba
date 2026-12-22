"""A CSP bloqueando (ADR 0017): a vigia dos E2E enxerga violações, e as telas que os
outros testes não visitam não têm nenhuma."""

import pytest
from playwright.sync_api import expect
from tests.fabricas import SENHA, criar_administrador

from .conftest import criar_com_totp, entrar

pytestmark = pytest.mark.django_db(transaction=True, serialized_rollback=True)


def test_script_inline_e_barrado_e_a_vigia_percebe(site):
    page = site("/")
    page.evaluate(
        "() => { const s = document.createElement('script');"
        " s.textContent = 'window.passou = true'; document.body.append(s); }"
    )
    assert page.evaluate("() => window.passou") is None
    expect(page.locator("body")).to_be_visible()
    assert site.violacoes_de_csp
    site.violacoes_de_csp.clear()


def test_admin_do_django_e_telas_de_conta_sem_violacoes(site):
    admin, segredo = criar_com_totp(criar_administrador)
    entrar(site, admin.email, SENHA, segredo)
    for caminho in (
        "/administracao/situacao/",
        "/administracao/auditoria/",
        "/administracao/professores/todos/",
        "/administracao/turmas/",
        "/admin/",
        "/admin/nucleo/eventoauditoria/",
        "/admin/contas/campus/add/",
        "/admin/contas/usuario/",
        "/contas/password/change/",
        "/contas/2fa/",
        "/contas/email/",
    ):
        site(caminho)
        site.page.wait_for_load_state("networkidle")
