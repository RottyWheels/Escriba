"""Telas no celular: nada vaza para o lado, menu, listagens em cartões e PDF no toque (ADR 0033)."""

import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from playwright.sync_api import expect
from tests import pdfs
from tests.fabricas import (
    SENHA,
    criar_aluno,
    criar_atividade,
    criar_professor,
    criar_redacao,
    criar_texto,
    criar_turma,
    encerrar_prazo,
    tipo,
)

from escriba.correcao import servicos as correcao

from .conftest import criar_com_totp, entrar, verificar_acessibilidade

pytestmark = pytest.mark.django_db(transaction=True, serialized_rollback=True)

CELULAR = {"width": 360, "height": 780}
TEMA = "Desafios da inclusão digital nas escolas públicas brasileiras e o papel da família"


def _nao_vaza(page):
    sobra = page.evaluate(
        "document.documentElement.scrollWidth - document.documentElement.clientWidth"
    )
    assert sobra <= 0, f"{page.url} vaza {sobra}px para o lado"


def test_telas_do_professor_cabem_em_360px(site):
    page = site.page
    professor, segredo = criar_com_totp(criar_professor, nome="Paula Professora")
    turma = criar_turma(professor)
    aluno = criar_aluno(turma, nome="Ana Aluna")
    texto = criar_texto(
        professor,
        texto="Fonte: https://www.exemplo.gov.br/educacao/relatorios/2026/inclusao-digital-nas-escolas",
    )
    atividade = criar_atividade(professor, turmas=[turma], textos=[texto], tema=TEMA)
    criar_redacao(aluno, atividade)
    entrar(site, professor.email, SENHA, segredo)
    page.wait_for_load_state("networkidle")
    page.set_viewport_size(CELULAR)

    for caminho in [
        f"/atividades/{atividade.pk}/",
        "/atividades/nova/",
        "/atividades/nova/temas/educacao/",
        f"/atividades/nova/tema/?de={atividade.pk}",
        "/atividades/nova/tema/#escrever",
        "/redacoes/",
        "/atividades/",
        "/turmas/",
        f"/turmas/{turma.pk}/",
    ]:
        site(caminho)
        _nao_vaza(page)

    # o código de entrada fica numa linha só
    assert page.locator("main dd code").evaluate("e => e.getClientRects().length") == 1

    # listagem em cartões: cada valor ocupa a largura do cartão, com o nome da coluna antes
    site("/redacoes/")
    celula = page.locator(".tabela--cartoes tbody td").first
    assert celula.bounding_box()["width"] > 260
    assert "Aluno" in celula.evaluate("e => getComputedStyle(e, '::before').content")
    verificar_acessibilidade(page, "redações recebidas no celular")


def test_menu_principal_no_celular_e_no_desktop(site):
    page = site.page
    aluno = criar_aluno(criar_turma())
    entrar(site, aluno.email, SENHA)
    page.wait_for_load_state("networkidle")

    botao = page.get_by_role("button", name="Menu", exact=True)
    painel = page.get_by_role("link", name="Painel", exact=True)
    site("/painel/")
    conta = page.locator("summary", has_text="Minha conta")
    expect(botao).to_be_hidden()
    expect(conta).to_be_visible()
    expect(painel).to_be_hidden()
    conta.click()
    expect(painel).to_be_visible()
    expect(page.get_by_role("button", name="Sair")).to_be_visible()
    verificar_acessibilidade(page, "menu da conta aberto")
    conta.click()
    expect(painel).to_be_hidden()

    page.set_viewport_size(CELULAR)
    expect(botao).to_be_visible()
    expect(painel).to_be_hidden()
    assert page.locator("header.topo").bounding_box()["height"] < 90
    botao.click()
    expect(conta).to_be_hidden()
    expect(painel).to_be_visible()
    expect(page.get_by_role("button", name="Sair")).to_be_visible()
    verificar_acessibilidade(page, "menu aberto no celular")
    page.keyboard.press("Escape")
    expect(painel).to_be_hidden()


def _arrastar(pagina, cdp, x, y):
    """Arrasta o dedo 200px para cima, como quem rola a página."""
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
    for passo in range(1, 21):
        cdp.send(
            "Input.dispatchTouchEvent",
            {"type": "touchMove", "touchPoints": [{"x": x + passo * 4, "y": y - passo * 10}]},
        )
        pagina.wait_for_timeout(30)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    pagina.wait_for_timeout(900)


def _rolou_sobre_o_pdf(pagina, cdp) -> bool:
    pagina.evaluate(
        "window.scrollTo(0, document.querySelector(\"[data-pagina='1']\")"
        ".getBoundingClientRect().top + scrollY - 90)"
    )
    pagina.wait_for_timeout(500)
    antes = pagina.evaluate("scrollY")
    _arrastar(pagina, cdp, 120, 400)
    return pagina.evaluate("scrollY") - antes > 50


def test_pdf_rola_com_o_dedo_e_so_marca_com_o_modo_ligado(site, browser):
    professor, segredo = criar_com_totp(criar_professor, nome="Paula Professora")
    turma = criar_turma(professor)
    aluno = criar_aluno(turma, nome="Ana Aluna")
    nome_pdf = default_storage.save("redacoes/e2e-toque.pdf", ContentFile(pdfs.simples(2)))
    redacao = criar_redacao(
        aluno,
        criar_atividade(professor, turmas=[turma]),
        formato="pdf",
        pdf_nome=nome_pdf,
        pdf_tamanho=1,
        pdf_paginas=2,
    )
    encerrar_prazo(redacao.atividade)

    entrar(site, professor.email, SENHA, segredo)
    site.page.wait_for_load_state("networkidle")
    contexto = browser.new_context(
        has_touch=True,
        is_mobile=True,
        viewport=CELULAR,
        locale="pt-BR",
        storage_state=site.page.context.storage_state(),
    )
    pagina = contexto.new_page()
    cdp = contexto.new_cdp_session(pagina)
    desenhada = "() => document.querySelector(\"[data-pagina='2'] canvas\").width !== 300"
    try:
        pagina.goto(f"{site.url}/redacoes/{redacao.pk}/correcao/")
        pagina.wait_for_function(desenhada)
        modo = pagina.get_by_role("button", name="Marcar área")
        menu = pagina.get_by_role("group", name="Marcar o trecho selecionado")
        expect(modo).to_have_attribute("aria-pressed", "false")
        expect(pagina.get_by_text("Pelo teclado: Tab até a página")).to_be_hidden()

        assert _rolou_sobre_o_pdf(pagina, cdp)
        expect(menu).to_be_hidden()

        modo.click()
        expect(modo).to_have_attribute("aria-pressed", "true")
        assert not _rolou_sobre_o_pdf(pagina, cdp)
        expect(menu).to_be_visible()

        # o aluno não marca nada: no resultado, o dedo sempre rola
        correcao.marcar_area(
            professor,
            redacao,
            pagina=1,
            x=0.1,
            y=0.1,
            largura=0.3,
            altura=0.1,
            tipo=tipo("argumentacao"),
        )
        correcao.salvar_notas(professor, redacao, notas=dict.fromkeys(correcao.COMPETENCIAS, 160))
        correcao.concluir(professor, redacao)
        pagina.goto(f"{site.url}/redacoes/{redacao.pk}/resultado/")
        pagina.wait_for_function(desenhada)
        assert _rolou_sobre_o_pdf(pagina, cdp)
    finally:
        contexto.close()


def test_copiar_o_codigo_da_turma(site):
    page = site.page
    professor, segredo = criar_com_totp(criar_professor, nome="Paula Professora")
    turma = criar_turma(professor)
    entrar(site, professor.email, SENHA, segredo)
    page.wait_for_load_state("networkidle")
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])

    site(f"/turmas/{turma.pk}/")
    page.get_by_role("button", name="Copiar o código de entrada").click()
    expect(page.locator(".copiar [role=status]")).to_have_text("Código copiado.")
    assert page.evaluate("navigator.clipboard.readText()") == turma.codigo
    verificar_acessibilidade(page, "turma com o código copiado")
