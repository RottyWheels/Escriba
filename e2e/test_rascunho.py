"""Rascunho automático e contador na tela de envio (ADR 0050)."""

import pytest
from playwright.sync_api import expect
from tests.fabricas import SENHA, criar_aluno, criar_atividade, criar_professor, criar_turma

from escriba.redacoes.models import Rascunho, Redacao

from .conftest import criar_com_totp, entrar, sair, verificar_acessibilidade

pytestmark = pytest.mark.django_db(transaction=True, serialized_rollback=True)


def test_rascunho_sobrevive_a_aba_fechada_e_some_no_envio(site):
    professor, _segredo = criar_com_totp(criar_professor)
    turma = criar_turma(professor)
    atividade = criar_atividade(professor, turmas=[turma], tema="Mobilidade urbana")
    aluno = criar_aluno(turma)
    page = site.page

    entrar(site, aluno.email, SENHA)
    expect(page).not_to_have_url(f"{site.url}/contas/login/")
    site(f"/atividades/{atividade.pk}/redacao/")
    campo = page.get_by_label("Texto da redação")
    campo.fill("A mobilidade urbana importa.")
    expect(page.get_by_text("Linhas: cerca de 1 de 30. Palavras: 4.")).to_be_visible()
    expect(page.get_by_text("Ainda não enviado.")).to_be_visible()

    campo.fill("palavra\n" * 31)
    expect(page.get_by_text("passou do limite de 30 linhas")).to_be_visible()
    verificar_acessibilidade(page, "envio com rascunho e excesso de linhas")

    # Recarregar antes da pausa: a saída da página manda o que falta.
    campo.fill("Última frase antes de fechar.")
    page.goto("about:blank")
    for _ in range(50):
        if Rascunho.objects.get().texto == "Última frase antes de fechar.":
            break
        page.wait_for_timeout(100)
    assert Rascunho.objects.get().texto == "Última frase antes de fechar."
    site(f"/atividades/{atividade.pk}/redacao/")
    expect(campo).to_have_value("Última frase antes de fechar.")
    expect(page.get_by_text("Rascunho ainda não enviado")).to_be_visible()
    # Recarregar também não perde a última frase.
    campo.fill("Frase antes de recarregar.")
    page.reload()
    expect(campo).to_have_value("Frase antes de recarregar.")
    assert not Redacao.objects.exists()

    # Sessão encerrada: avisa, e volta a salvar depois de entrar de novo em outra aba.
    cookies = page.context.cookies()
    page.context.clear_cookies(name="sessionid")
    campo.fill("Escrito sem sessão.")
    expect(page.get_by_text("Sua sessão terminou")).to_be_visible()
    page.context.add_cookies([c for c in cookies if c["name"] == "sessionid"])
    campo.fill("Escrito depois de voltar.")
    expect(page.get_by_text("Ainda não enviado.")).to_be_visible(timeout=20_000)
    expect(page.get_by_text("Sua sessão terminou")).to_be_hidden()

    page.get_by_role("button", name="Enviar redação").click()
    expect(page.get_by_text("Aguardando correção")).to_be_visible()
    assert Redacao.objects.get().texto == "Escrito depois de voltar."
    assert not Rascunho.objects.exists()


def test_sair_apaga_o_texto_guardado_e_voltar_nao_mostra_a_pagina(site):
    """ADR 0067: depois de sair, nada da redação fica no navegador."""
    professor, _segredo = criar_com_totp(criar_professor)
    turma = criar_turma(professor)
    atividade = criar_atividade(professor, turmas=[turma])
    aluno = criar_aluno(turma)
    page = site.page

    entrar(site, aluno.email, SENHA)
    expect(page).not_to_have_url(f"{site.url}/contas/login/")
    site(f"/atividades/{atividade.pk}/redacao/")
    page.get_by_label("Texto da redação").fill("Frase que não pode ficar no computador.")
    page.evaluate("sessionStorage.setItem('escriba:rascunho:0:antigo', 'sobra')")
    sair(site)
    expect(page).to_have_url(f"{site.url}/")

    assert page.evaluate("Object.keys(sessionStorage)") == []
    for _ in range(50):
        if Rascunho.objects.filter(texto="Frase que não pode ficar no computador.").exists():
            break
        page.wait_for_timeout(100)
    assert Rascunho.objects.get().texto == "Frase que não pode ficar no computador."
    page.go_back()
    expect(page.get_by_text("Frase que não pode ficar no computador.")).to_have_count(0)
    expect(page.get_by_label("Texto da redação")).to_have_count(0)
