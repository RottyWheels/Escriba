"""Correção de redação em texto (só pelo teclado) e em PDF, e o resultado do aluno (RF20 a RF30)."""

import re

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
    criar_turma,
    encerrar_prazo,
)

from .conftest import criar_com_totp, entrar, sair, verificar_acessibilidade

pytestmark = pytest.mark.django_db(transaction=True, serialized_rollback=True)

PAGINAS_DESENHADAS = "() => document.querySelector(\"[data-pagina='2'] canvas\").width !== 300"

TEXTO = (
    "A leitura forma cidadãos críticos. Sem leitura, a escola perde força.\n"
    "Por isso, o governo deve investir em bibliotecas."
)


def test_professor_corrige_texto_e_pdf_e_o_aluno_ve_o_resultado(site):
    page = site.page
    professor, segredo = criar_com_totp(criar_professor, nome="Paula Professora")
    turma = criar_turma(professor)
    aluno = criar_aluno(turma, nome="Ana Aluna")
    em_texto = criar_redacao(
        aluno, criar_atividade(professor, turmas=[turma], tema="Leitura"), texto=TEXTO
    )
    nome_pdf = default_storage.save("redacoes/e2e.pdf", ContentFile(pdfs.simples(2)))
    em_pdf = criar_redacao(
        aluno,
        criar_atividade(professor, turmas=[turma], tema="Cultura digital"),
        formato="pdf",
        pdf_nome=nome_pdf,
        pdf_tamanho=1,
        pdf_paginas=2,
    )
    encerrar_prazo(em_texto.atividade)
    encerrar_prazo(em_pdf.atividade)

    entrar(site, professor.email, SENHA, segredo)
    site("/redacoes/")
    verificar_acessibilidade(page, "redações recebidas")
    site(f"/redacoes/{em_texto.pk}/correcao/")
    verificar_acessibilidade(page, "corrigir texto")

    # Marcador no texto só pelo teclado (ADR 0016): as setas escolhem a palavra, Shift
    # estende o trecho e Enter abre o menu
    folha = page.locator("[data-folha]")
    folha.focus()
    for _ in range(6):
        page.keyboard.press("ArrowRight")
    assert page.evaluate("document.getSelection().toString()") == "Sem"
    page.keyboard.press("Shift+ArrowRight")
    assert page.evaluate("document.getSelection().toString()") == "Sem leitura"
    page.keyboard.press("Enter")
    menu = page.get_by_role("group", name="Marcar o trecho selecionado")
    expect(menu.get_by_role("button").first).to_be_focused()
    page.keyboard.press("Shift+Tab")
    expect(menu.get_by_label("Comentário (opcional)")).to_be_focused()
    page.keyboard.type("Use vírgula depois do adjunto.")
    page.keyboard.press("Tab")
    page.keyboard.press("ArrowRight")
    expect(menu.get_by_role("button", name="GRA: Gramática")).to_be_focused()
    page.keyboard.press("Enter")
    marcadores = page.get_by_role("region", name="Marcadores (1)")
    expect(marcadores).to_be_visible()
    # RNF12: o tipo aparece por extenso e pela sigla, não só pela cor
    expect(marcadores.get_by_role("listitem")).to_contain_text("Gramática")
    expect(marcadores.get_by_role("listitem")).to_contain_text("Sem leitura")
    verificar_acessibilidade(page, "corrigir texto com marcador")

    # Notas das cinco competências, comentário geral e conclusão
    notas = page.get_by_role("region", name="Notas")
    # Motivo de nota zero (ADR 0054): zera as cinco; desfazer devolve o que havia
    motivo = notas.get_by_label("Nota zero na redação inteira")
    motivo.select_option("fuga_ao_tema")
    expect(page.locator("output[data-soma]")).to_have_text("0")
    motivo.select_option("")
    expect(page.locator("output[data-soma]")).to_have_text("—")
    notas.get_by_text("Quando a redação recebe zero").click()
    # A descrição do nível aparece no foco e no mouse, e sai com Esc (ADR 0065)
    primeira = notas.get_by_role("group", name=re.compile("^Competência 1:"))
    dica = page.locator("[data-dica-nota]:visible")
    primeira.get_by_role("radio", name=re.compile("^160 ")).hover()
    expect(dica).to_contain_text("Demonstra bom domínio")
    page.keyboard.press("Escape")
    expect(dica).to_have_count(0)
    primeira.get_by_role("radio", name=re.compile("^200 ")).click()
    expect(dica).to_contain_text("Demonstra excelente domínio")
    page.keyboard.press("ArrowLeft")
    expect(dica).to_contain_text("Demonstra bom domínio")
    expect(dica).to_have_count(1)
    verificar_acessibilidade(page, "corrigir texto com a descrição do nível")
    page.keyboard.press("Escape")
    for competencia, nota in zip(range(1, 6), ["160", "120", "160", "200", "120"], strict=True):
        notas.get_by_role("group", name=re.compile(f"^Competência {competencia}:")).get_by_role(
            "radio", name=re.compile(f"^{nota} ")
        ).check()
    expect(page.locator("output[data-soma]")).to_have_text("760")
    page.get_by_role("textbox", name="Comentário geral", exact=True).fill(
        "Bom texto. Cuide da vírgula."
    )
    page.get_by_role("button", name="Concluir correção").click()
    expect(page.get_by_text("Correção concluída. O aluno já pode ver o resultado.")).to_be_visible()
    verificar_acessibilidade(page, "correção concluída")

    # PDF: o PDF.js desenha as páginas e o professor arrasta sobre a primeira
    site(f"/redacoes/{em_pdf.pk}/correcao/")
    pagina = page.locator("[data-pagina='1'] canvas")
    expect(pagina).to_be_visible()
    # O arrasto da página 1 vale depois que ela é desenhada. A página 2 só ganha tamanho
    # (o canvas nasce com 300 px) depois disso.
    page.wait_for_function(PAGINAS_DESENHADAS)
    verificar_acessibilidade(page, "corrigir PDF")
    caixa = pagina.bounding_box()
    page.mouse.move(caixa["x"] + caixa["width"] * 0.1, caixa["y"] + caixa["height"] * 0.1)
    page.mouse.down()
    page.mouse.move(caixa["x"] + caixa["width"] * 0.5, caixa["y"] + caixa["height"] * 0.2, steps=5)
    page.mouse.up()
    # A área preenche os campos escondidos do menu, que é o formulário
    menu = page.get_by_role("group", name="Marcar o trecho selecionado")
    expect(menu.locator("[name='pagina']")).to_have_value("1")
    expect(menu.locator("[name='largura']")).not_to_have_value("")
    menu.get_by_label("Comentário (opcional)").fill("Desenvolva o argumento.")
    menu.get_by_role("button", name="Argumentação").click()
    expect(page.get_by_role("region", name="Marcadores (1)")).to_contain_text("Argumentação")
    expect(page.locator("[data-pagina='1'] .area-pdf")).to_have_count(1)
    verificar_acessibilidade(page, "corrigir PDF com marcador")

    # PDF só pelo teclado: a primeira seta mostra a área, Shift muda o tamanho e Enter abre o menu
    page.wait_for_function(PAGINAS_DESENHADAS)
    segunda = page.locator("[data-pagina='2'][tabindex='0']")
    segunda.focus()
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Shift+ArrowRight")
    page.keyboard.press("Enter")
    expect(menu.get_by_role("button").first).to_be_focused()
    expect(menu.locator("[name='pagina']")).to_have_value("2")
    expect(menu.locator("[name='y']")).to_have_value("12")
    expect(menu.locator("[name='largura']")).to_have_value("32")
    page.keyboard.press("Enter")
    expect(page.get_by_role("region", name="Marcadores (2)")).to_contain_text("Ortografia")
    expect(page.locator("[data-pagina='2'] button.area-pdf")).to_have_count(1)
    # No PDF, a área abre o painel do marcador com o comentário e o botão de remover
    page.locator("[data-pagina='1'] button.area-pdf").click()
    painel = page.get_by_role("dialog")
    expect(painel).to_contain_text("Desenvolva o argumento.")
    expect(painel.get_by_role("button", name="Remover o marcador 1")).to_be_visible()
    page.keyboard.press("Escape")
    expect(painel).to_be_hidden()
    notas = page.get_by_role("region", name="Notas")
    for competencia in range(1, 6):
        notas.get_by_role("group", name=re.compile(f"^Competência {competencia}:")).get_by_role(
            "radio", name="200 Excelente"
        ).check()
    page.get_by_role("button", name="Concluir correção").click()
    expect(page.get_by_text("Correção concluída. O aluno já pode ver o resultado.")).to_be_visible()
    sair(site)

    # O aluno vê os dois resultados
    entrar(site, aluno.email, SENHA)
    site("/minhas-redacoes/")
    verificar_acessibilidade(page, "minhas redações corrigidas")
    page.get_by_role("row", name=re.compile("^Leitura")).get_by_role(
        "link", name="Ver a correção"
    ).click()
    expect(page.get_by_text("760")).to_be_visible()
    expect(page.get_by_text("Bom texto. Cuide da vírgula.")).to_be_visible()
    expect(page.get_by_role("region", name="Marcadores (1)")).to_contain_text("Gramática")
    # RNF12: na folha, o trecho marcado leva o número e a sigla, além da cor
    expect(page.locator("[data-folha] .selo-c").first).to_have_text(re.compile(r"^1 [A-Z]+\b"))
    expect(page.get_by_role("link", name="Denunciar esta correção")).to_be_visible()
    verificar_acessibilidade(page, "resultado em texto")
    site(f"/redacoes/{em_pdf.pk}/resultado/")
    expect(page.locator(".nota-grande")).to_have_text("1000")
    expect(page.locator("[data-pagina='1'] .area-pdf")).to_have_count(1)
    page.wait_for_function(PAGINAS_DESENHADAS)
    verificar_acessibilidade(page, "resultado em PDF")


SELECIONAR_TRECHO = """trecho => {
  const folha = document.querySelector("[data-folha]");
  const no = folha.firstChild;
  const inicio = no.data.indexOf(trecho);
  const range = document.createRange();
  range.setStart(no, inicio);
  range.setEnd(no, inicio + trecho.length);
  const selecao = document.getSelection();
  selecao.removeAllRanges();
  selecao.addRange(range);
  folha.dispatchEvent(new PointerEvent("pointerup", {bubbles: true}));
}"""


def test_menu_flutuante_marca_o_trecho_selecionado(site):
    page = site.page
    professor, segredo = criar_com_totp(criar_professor, nome="Paula Professora")
    turma = criar_turma(professor)
    aluno = criar_aluno(turma, nome="Ana Aluna")
    redacao = criar_redacao(
        aluno, criar_atividade(professor, turmas=[turma], tema="Leitura"), texto=TEXTO
    )
    encerrar_prazo(redacao.atividade)
    entrar(site, professor.email, SENHA, segredo)
    site(f"/redacoes/{redacao.pk}/correcao/")

    menu = page.get_by_role("group", name="Marcar o trecho selecionado")
    expect(menu).to_be_hidden()

    # Mouse: selecionar mostra o menu; Esc fecha e devolve a seleção
    page.evaluate(SELECIONAR_TRECHO, "Sem leitura")
    expect(menu).to_be_visible()
    # O botão mostra só a sigla e se chama pelo nome; o que é cada sigla está na legenda
    gramatica = menu.get_by_role("button", name="GRA: Gramática", exact=True)
    expect(gramatica).not_to_contain_text("Gramática")
    legenda = page.get_by_role("region", name="Legenda dos marcadores")
    expect(legenda).to_be_visible()
    expect(legenda).to_contain_text("Gramática")
    verificar_acessibilidade(page, "menu de marcadores aberto")
    page.keyboard.press("Escape")
    expect(menu).to_be_hidden()
    assert page.evaluate("document.getSelection().toString()") == "Sem leitura"

    # Teclado: Alt+M entra no menu, o primeiro tipo recebe o foco, e a seta troca de botão
    page.evaluate(SELECIONAR_TRECHO, "Sem leitura")
    expect(menu).to_be_visible()
    page.keyboard.press("Alt+m")
    expect(menu.get_by_role("button").first).to_be_focused()
    page.keyboard.press("ArrowRight")
    expect(menu.get_by_role("button").nth(1)).to_be_focused()
    menu.get_by_label("Comentário (opcional)").fill("Use vírgula depois do adjunto.")
    menu.get_by_role("button", name="Gramática").click()

    marcadores = page.get_by_role("region", name="Marcadores (1)")
    expect(marcadores).to_contain_text("Gramática")
    expect(marcadores).to_contain_text("Sem leitura")
    expect(marcadores).to_contain_text("Use vírgula depois do adjunto.")
    expect(menu).to_be_hidden()


# Seleciona o trecho procurando só nos nós do texto da redação (sem os selos dos marcadores).
SELECIONAR_COM_MARCADORES = """trecho => {
  const folha = document.querySelector("[data-folha]");
  const andar = document.createTreeWalker(folha, NodeFilter.SHOW_TEXT);
  while (andar.nextNode()) {
    const no = andar.currentNode;
    if (no.parentElement.closest("[data-fora-do-texto]")) continue;
    const inicio = no.data.indexOf(trecho);
    if (inicio < 0) continue;
    const range = document.createRange();
    range.setStart(no, inicio);
    range.setEnd(no, inicio + trecho.length);
    const selecao = document.getSelection();
    selecao.removeAllRanges();
    selecao.addRange(range);
    folha.dispatchEvent(new PointerEvent("pointerup", {bubbles: true}));
    return true;
  }
  return false;
}"""


def test_comentario_aparece_na_dica_do_trecho_marcado(site):
    page = site.page
    professor, segredo = criar_com_totp(criar_professor, nome="Paula Professora")
    turma = criar_turma(professor)
    aluno = criar_aluno(turma, nome="Ana Aluna")
    redacao = criar_redacao(
        aluno, criar_atividade(professor, turmas=[turma], tema="Leitura"), texto=TEXTO
    )
    encerrar_prazo(redacao.atividade)
    entrar(site, professor.email, SENHA, segredo)
    # Sem esperar o fim do login, o redirecionamento dele pode passar por cima da visita.
    page.wait_for_url(f"{site.url}/atividades/")
    site(f"/redacoes/{redacao.pk}/correcao/")

    menu = page.get_by_role("group", name="Marcar o trecho selecionado")
    assert page.evaluate(SELECIONAR_COM_MARCADORES, "Sem leitura")
    menu.get_by_label("Comentário (opcional)").fill("Use vírgula depois do adjunto.")
    menu.get_by_role("button", name="Gramática").click()
    expect(page.get_by_role("region", name="Marcadores (1)")).to_be_visible()

    def conferir_a_dica(tela):
        dica = page.locator("[data-dica-marcador]")
        marca = page.locator("[data-folha] .marca[data-comentarios]")
        expect(dica).to_be_hidden()
        # Mouse: aparece ao passar e continua quando o ponteiro vai para cima dela
        marca.hover(position={"x": 12, "y": 10})
        expect(dica).to_be_visible()
        expect(dica).to_contain_text("Use vírgula depois do adjunto.")
        verificar_acessibilidade(page, f"dica do marcador aberta ({tela})")
        dica.hover()
        page.wait_for_timeout(600)
        expect(dica).to_be_visible()
        # Esc dispensa sem mover o ponteiro
        page.keyboard.press("Escape")
        expect(dica).to_be_hidden()
        # Sair com o ponteiro também fecha
        page.mouse.move(2, 2)
        marca.hover(position={"x": 12, "y": 10})
        expect(dica).to_be_visible()
        page.mouse.move(2, 2)
        expect(dica).to_be_hidden()
        # Teclado: o foco no link do marcador mostra a dica, e Esc dispensa sem tirar o foco
        link = page.locator("[data-folha] [data-marcador='1']")
        link.focus()
        expect(dica).to_be_visible()
        page.keyboard.press("Escape")
        expect(dica).to_be_hidden()
        expect(link).to_be_focused()
        link.blur()

    conferir_a_dica("correção")

    # A lista não ocupa a coluna (ADR 0043), mas continua para o leitor de tela
    lista = page.get_by_role("region", name="Marcadores (1)")
    expect(lista).to_contain_text("Use vírgula depois do adjunto.")
    assert lista.locator("..").evaluate("e => e.getBoundingClientRect().width") <= 1
    expect(lista.get_by_role("button")).to_have_count(0)

    # Os selos e a dica não entram nas posições: selecionar dentro do trecho marcado e
    # depois dele dá os mesmos índices do texto original.
    for trecho in ("m leit", "bibliotecas"):
        assert page.evaluate(SELECIONAR_COM_MARCADORES, trecho)
        inicio = TEXTO.index(trecho)
        expect(page.locator("[data-menu-selecao] [name='inicio']")).to_have_value(str(inicio))
        expect(page.locator("[data-menu-selecao] [name='fim']")).to_have_value(
            str(inicio + len(trecho))
        )
        expect(menu).to_be_visible()
        page.keyboard.press("Escape")
        expect(menu).to_be_hidden()
        page.evaluate("document.getSelection().removeAllRanges()")

    site(f"/redacoes/{redacao.pk}/resultado/")
    conferir_a_dica("resultado")

    # No resultado, o selo abre o mesmo painel, sem o botão de remover
    page.locator("[data-folha] button[data-marcador='1']").click()
    painel = page.get_by_role("dialog")
    expect(painel).to_contain_text("Use vírgula depois do adjunto.")
    expect(painel.get_by_role("button", name="Remover o marcador 1")).to_have_count(0)
    verificar_acessibilidade(page, "painel do marcador no resultado")
    page.keyboard.press("Escape")
    expect(painel).to_be_hidden()

    # O professor remove pelo selo, só com o teclado; Esc fecha o painel sem remover
    site(f"/redacoes/{redacao.pk}/correcao/")
    selo = page.locator("[data-folha] button[data-marcador='1']")
    painel = page.get_by_role("dialog")
    selo.focus()
    page.keyboard.press("Enter")
    expect(painel).to_contain_text("Use vírgula depois do adjunto.")
    verificar_acessibilidade(page, "painel do marcador aberto")
    page.keyboard.press("Escape")
    expect(painel).to_be_hidden()
    selo.focus()
    page.keyboard.press("Enter")
    page.keyboard.press("Tab")
    remover = painel.get_by_role("button", name="Remover o marcador 1")
    expect(remover).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.get_by_text("Marcador removido.")).to_be_visible()
    lista = page.get_by_role("region", name="Marcadores (0)")
    expect(lista).to_contain_text("Esta correção não tem marcadores.")
