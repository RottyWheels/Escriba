"""Tema escuro no navegador (ADR 0062): segue o aparelho, obedece à escolha e passa no axe."""

import re

import pytest
from playwright.sync_api import expect
from tests.fabricas import SENHA, criar_aluno, criar_turma

from .conftest import entrar, verificar_acessibilidade

pytestmark = pytest.mark.django_db(transaction=True, serialized_rollback=True)

FUNDO_CLARO = "rgb(246, 239, 223)"
FUNDO_ESCURO = "rgb(25, 21, 16)"


def _fundo(page):
    return page.evaluate("getComputedStyle(document.documentElement).backgroundColor")


def _logo(page, seletor):
    return page.locator(seletor).evaluate(
        "async img => { await img.decode(); return img.currentSrc }"
    )


def test_automatico_segue_o_aparelho(site):
    page = site.page
    page.emulate_media(color_scheme="light")
    site("/")
    assert _fundo(page) == FUNDO_CLARO
    assert "escuro" not in _logo(page, ".abertura img")

    page.emulate_media(color_scheme="dark")
    site("/")
    assert _fundo(page) == FUNDO_ESCURO
    assert "escuro" in _logo(page, ".abertura img")
    assert "escuro" in _logo(page, ".topo__marca img")
    verificar_acessibilidade(page, "página inicial no escuro")
    site("/contas/login/")
    verificar_acessibilidade(page, "entrar no escuro")

    # O papel impresso é claro, mesmo com o aparelho no escuro.
    page.emulate_media(media="print", color_scheme="dark")
    assert _fundo(page) == FUNDO_CLARO


def test_escolha_em_minha_conta(site):
    page = site.page
    page.emulate_media(color_scheme="light")
    aluno = criar_aluno(criar_turma())
    entrar(site, aluno.email, SENHA)
    site("/painel/")

    page.locator("summary", has_text="Minha conta").click()
    page.get_by_role("button", name="Escuro").click()
    expect(page).to_have_url(re.compile(r"/painel/$"))
    assert _fundo(page) == FUNDO_ESCURO
    assert "escuro" in _logo(page, ".topo__marca img")
    page.locator("summary", has_text="Minha conta").click()
    expect(page.get_by_role("button", name="Escuro")).to_have_attribute("aria-pressed", "true")
    verificar_acessibilidade(page, "painel do aluno no escuro, com o menu aberto")

    page.get_by_role("button", name="Automático").click()
    assert _fundo(page) == FUNDO_CLARO
