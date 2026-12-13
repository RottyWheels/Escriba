"""Acesso negado pela interface (ADR 0016 e 0017): 302 para o login, 403 e 404."""

import pytest
from playwright.sync_api import expect
from tests.fabricas import SENHA, criar_aluno, criar_redacao, criar_turma

from .conftest import entrar, verificar_acessibilidade

pytestmark = pytest.mark.django_db(transaction=True, serialized_rollback=True)


def test_acesso_negado_pela_interface(site):
    page = site.page
    turma = criar_turma()
    redacao = criar_redacao(criar_aluno(turma))
    colega = criar_aluno(turma, nome="Caio Colega")

    # Anônimo vai para o login
    site(f"/redacoes/{redacao.pk}/")
    expect(page).to_have_url(f"{site.url}/contas/login/?next=/redacoes/{redacao.pk}/")

    entrar(site, colega.email, SENHA)
    # Perfil sem permissão: 403
    resposta = page.goto(f"{site.url}/turmas/nova/")
    assert resposta.status == 403
    expect(page.get_by_role("heading", name="Você não pode fazer isso")).to_be_visible()
    verificar_acessibilidade(page, "acesso negado (403)")
    # Redação de outro aluno: 404, sem dizer que ela existe
    resposta = page.goto(f"{site.url}/redacoes/{redacao.pk}/")
    assert resposta.status == 404
    expect(page.get_by_role("heading", name="Página não encontrada")).to_be_visible()
    verificar_acessibilidade(page, "não encontrada (404)")
    # A correção da redação de outro aluno também não aparece
    assert page.goto(f"{site.url}/redacoes/{redacao.pk}/correcao/").status == 403
    assert page.goto(f"{site.url}/redacoes/{redacao.pk}/resultado/").status == 404
