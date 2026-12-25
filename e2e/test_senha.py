"""O botão "Mostrar" dos campos de senha (static/js/senha.js)."""

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.django_db(transaction=True, serialized_rollback=True)


def test_mostrar_e_ocultar_a_senha_no_login(site):
    page = site("/contas/login/")
    campo = page.locator('input[name="password"]')
    campo.fill("uma senha digitada")
    expect(campo).to_have_attribute("type", "password")

    page.get_by_role("button", name="Mostrar senha").click()
    expect(campo).to_have_attribute("type", "text")
    expect(campo).to_have_value("uma senha digitada")

    page.get_by_role("button", name="Ocultar senha").click()
    expect(campo).to_have_attribute("type", "password")


def test_cada_campo_do_cadastro_tem_o_seu_botao(site):
    page = site("/contas/signup/?perfil=aluno")
    botoes = page.get_by_role("button", name="Mostrar senha")
    expect(botoes).to_have_count(2)
    botoes.first.click()
    expect(page.locator('input[name="password1"]')).to_have_attribute("type", "text")
    expect(page.locator('input[name="password2"]')).to_have_attribute("type", "password")
