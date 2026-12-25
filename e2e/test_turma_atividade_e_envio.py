"""Turma, entrada do aluno, atividade e envio da redação em texto e em PDF (RF05 a RF19)."""

import re

import pytest
from playwright.sync_api import expect
from tests import pdfs
from tests.fabricas import SENHA, criar_atividade, criar_campus, criar_professor

from escriba.contas.models import Turma

from .conftest import criar_com_totp, entrar, link_do_email, sair, verificar_acessibilidade

pytestmark = pytest.mark.django_db(transaction=True, serialized_rollback=True)


def test_professor_monta_a_turma_e_o_aluno_envia_a_redacao(site, mailoutbox, tmp_path):
    page = site.page
    criar_campus("Campus Salvador")
    professor, segredo = criar_com_totp(criar_professor, nome="Paula Professora")

    # Professor cria a turma
    entrar(site, professor.email, SENHA, segredo)
    expect(page).to_have_url(f"{site.url}/atividades/")  # RF04
    site("/painel/")
    page.get_by_role("link", name="Criar turma").click()
    verificar_acessibilidade(page, "nova turma")
    page.get_by_label("Nome").fill("3º A")
    page.get_by_label("Campus").select_option(label="Campus Salvador")
    page.get_by_role("button", name="Salvar").or_(
        page.get_by_role("button", name="Criar")
    ).first.click()
    expect(page.get_by_role("heading", name="3º A")).to_be_visible()
    verificar_acessibilidade(page, "turma")
    codigo = page.locator("code").inner_text()
    url_turma = page.url.removeprefix(site.url)

    # Atividade nova: temática, tema com o texto motivador, turmas e prazo (ADR 0071)
    site("/atividades/nova/")
    verificar_acessibilidade(page, "escolher a temática")
    page.get_by_role("link", name=re.compile("^Educação")).click()
    verificar_acessibilidade(page, "temas da temática")
    page.get_by_role("link", name="Criar tema novo").click()
    page.get_by_role("button", name="Continuar para turmas e prazo").click()
    expect(page.get_by_text("Falta: o tema, o título do texto 1")).to_be_visible()
    verificar_acessibilidade(page, "tema e textos")
    page.get_by_label("Tema da redação").fill("Desafios para a formação de leitores no Brasil")
    page.get_by_label("Título do texto").fill("Dados sobre leitura no Brasil")
    page.get_by_label("Texto", exact=True).fill(
        "Metade dos brasileiros não leu um livro no último ano."
    )
    # Um segundo texto, criado e tirado, não vai para a atividade.
    page.get_by_role("button", name="Adicionar texto").click()
    page.get_by_role("button", name="Tirar").last.click()
    page.get_by_role("button", name="Continuar para turmas e prazo").click()
    expect(page).to_have_url(re.compile("#quando$"))
    page.get_by_label("3º A").check()
    page.get_by_role("button", name="1 semana").click()
    expect(page.get_by_text("Os alunos entregam até")).to_be_visible()
    verificar_acessibilidade(page, "turmas e prazo")
    page.get_by_role("button", name="Ver como o aluno").click()
    expect(page.get_by_role("dialog")).to_contain_text("Metade dos brasileiros")
    verificar_acessibilidade(page, "prévia do aluno")
    page.get_by_role("button", name="Fechar").click()
    # Voltar do navegador leva ao tema sem perder o que foi escrito.
    page.go_back()
    expect(page.get_by_label("Título do texto").first).to_have_value(
        "Dados sobre leitura no Brasil"
    )
    page.go_forward()
    page.get_by_role("button", name="Criar atividade").click()
    expect(page.get_by_text("Aberta")).to_be_visible()
    verificar_acessibilidade(page, "atividade")
    sair(site)

    # Aluno se cadastra e pede para entrar na turma
    site("/contas/signup/")
    page.get_by_role("link", name="Sou aluno").click()
    page.get_by_label("Nome completo").fill("Ana Aluna")
    page.get_by_label("Email").fill("ana@exemplo.edu.br")
    page.get_by_label("Matrícula").fill("20261234")
    page.get_by_label("Senha", exact=True).fill(SENHA)
    page.get_by_label("Senha (novamente)").fill(SENHA)
    page.get_by_label("Tenho 12 anos ou mais").check()
    page.get_by_label("Li e aceito").check()
    page.get_by_role("button", name="Criar conta").click()
    site(link_do_email(mailoutbox, "confirm"))
    page.get_by_role("button", name="Confirmar").click()
    entrar(site, "ana@exemplo.edu.br", SENHA)
    verificar_acessibilidade(page, "painel do aluno sem turma")
    # Sem turma, o formulário do código já vem aberto no painel (ADR 0059).
    page.get_by_label("Código da turma").fill(codigo.lower())
    page.get_by_role("button", name="Pedir entrada").click()
    expect(page.get_by_text("aguardando", exact=False).first).to_be_visible()
    verificar_acessibilidade(page, "pedido de entrada enviado")
    sair(site)

    # Professor aprova a entrada; uma segunda atividade da turma vai receber o PDF
    entrar(site, professor.email, SENHA, segredo)
    site(url_turma)
    page.get_by_role("button", name="Aprovar Ana Aluna").click()
    expect(page.get_by_role("region", name="Alunos").get_by_text("Ana Aluna")).to_be_visible()
    sair(site)
    turma = Turma.objects.get()
    criar_atividade(professor, turmas=[turma], tema="A cultura digital e a leitura")

    # Aluno envia uma redação em texto e outra em PDF
    entrar(site, "ana@exemplo.edu.br", SENHA)
    site("/minhas-atividades/")
    verificar_acessibilidade(page, "minhas atividades")
    abertas = page.get_by_role("region", name="Abertas")
    abertas.get_by_role("listitem").filter(has_text="formação de leitores").get_by_role(
        "link", name="Escrever"
    ).click()
    verificar_acessibilidade(page, "enviar redação")
    page.get_by_label("Escrever aqui").check()
    page.get_by_label("Texto da redação").fill(
        "A formação de leitores no Brasil enfrenta desafios. A leitura precisa de tempo."
    )
    page.get_by_role("button", name="Enviar redação").click()
    expect(page.get_by_text("Aguardando correção")).to_be_visible()
    verificar_acessibilidade(page, "redação enviada em texto")

    arquivo = tmp_path / "redacao.pdf"
    arquivo.write_bytes(pdfs.simples())
    site("/minhas-atividades/")
    abertas.get_by_role("listitem").filter(has_text="cultura digital").get_by_role(
        "link", name="Escrever"
    ).click()
    page.get_by_label("Enviar um PDF").check()
    page.get_by_label("Arquivo PDF").set_input_files(arquivo)
    page.get_by_role("button", name="Enviar redação").click()
    expect(page.get_by_text("Enviada em PDF, com 1 página")).to_be_visible()
    verificar_acessibilidade(page, "redação enviada em PDF")
    site("/minhas-redacoes/")
    expect(page.get_by_role("row", name=re.compile("Aguardando correção"))).to_have_count(2)
    verificar_acessibilidade(page, "minhas redações")
