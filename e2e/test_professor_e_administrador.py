"""Cadastro do professor, aprovação pelo administrador e ativação do MFA (RF01 a RF04)."""

import pytest
from playwright.sync_api import expect
from tests.fabricas import SENHA, criar_administrador

from .conftest import (
    codigo_totp,
    criar_com_totp,
    entrar,
    link_do_email,
    sair,
    verificar_acessibilidade,
)

pytestmark = pytest.mark.django_db(transaction=True, serialized_rollback=True)


def test_professor_se_cadastra_e_o_administrador_aprova(site, mailoutbox):
    page = site.page
    admin, segredo_admin = criar_com_totp(criar_administrador, email="admin@exemplo.edu.br")

    # Cadastro do professor
    site("/contas/signup/")
    verificar_acessibilidade(page, "escolha do perfil")
    page.get_by_role("link", name="Sou professor").click()
    verificar_acessibilidade(page, "cadastro")
    page.get_by_label("Nome completo").fill("Paula Professora")
    page.get_by_label("Email").fill("paula@exemplo.edu.br")
    page.get_by_label("SIAPE").fill("1234567")
    page.get_by_label("Senha:", exact=True).fill(SENHA)
    page.get_by_label("Senha (novamente)").fill(SENHA)
    page.get_by_label("Li e aceito").check()
    page.get_by_role("button", name="Cadastrar-se").click()
    verificar_acessibilidade(page, "verifique seu email")

    site(link_do_email(mailoutbox, "confirm"))
    verificar_acessibilidade(page, "confirmar email")
    page.get_by_role("button", name="Confirmar").click()
    # Professor novo: o MFA é obrigatório antes de qualquer tela (ADR 0017)
    entrar(site, "paula@exemplo.edu.br", SENHA)
    # MFA obrigatório: o allauth pede a senha de novo antes de ativar o TOTP
    page.get_by_label("Senha:").fill(SENHA)
    page.get_by_role("button", name="Confirmar").click()
    verificar_acessibilidade(page, "ativar o TOTP")
    segredo = page.get_by_label("Segredo do autenticador").input_value()
    page.get_by_label("Código do autenticador").fill(codigo_totp(segredo))
    page.get_by_role("button", name="Ativar").click()
    expect(page.get_by_role("heading", name="Códigos de recuperação")).to_be_visible()
    verificar_acessibilidade(page, "códigos de recuperação")
    site("/painel/")
    expect(page.get_by_text("aguardando a aprovação do administrador")).to_be_visible()
    verificar_acessibilidade(page, "painel do professor pendente")
    sair(site)

    # O administrador aprova
    entrar(site, admin.email, SENHA, segredo_admin)
    verificar_acessibilidade(page, "painel do administrador")
    page.get_by_role("link", name="1 professor aguardando aprovação").click()
    verificar_acessibilidade(page, "professores pendentes")
    page.get_by_role("button", name="Aprovar Paula Professora").click()
    expect(page.get_by_text("Nenhum professor aguardando aprovação.")).to_be_visible()
    sair(site)

    entrar(site, "paula@exemplo.edu.br", SENHA, segredo)
    expect(page).to_have_url(f"{site.url}/atividades/")  # RF04
    site("/painel/")
    expect(page.get_by_role("region", name="Suas turmas")).to_be_visible()
    verificar_acessibilidade(page, "painel do professor aprovado")
