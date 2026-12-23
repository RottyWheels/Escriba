"""Os painéis interativos no navegador (ADR 0059): abrir e decidir na própria tela,
filtrar, buscar, trocar de aba, sem violações da CSP nem do axe."""

import re

import pytest
from django.utils import timezone
from playwright.sync_api import expect
from tests.fabricas import (
    SENHA,
    criar_administrador,
    criar_aluno,
    criar_atividade,
    criar_correcao,
    criar_professor,
    criar_redacao_vencida,
    criar_turma,
    encerrar_prazo,
)

from .conftest import criar_com_totp, entrar, verificar_acessibilidade

pytestmark = pytest.mark.django_db(transaction=True, serialized_rollback=True)


def test_painel_do_administrador(site):
    page = site.page
    admin, segredo = criar_com_totp(criar_administrador)
    criar_professor(aprovado=False, nome="Marina Pendente")
    entrar(site, admin.email, SENHA, segredo)
    site("/painel/")

    cartao = page.get_by_role("button", name="Professor aguardando aprovação")
    expect(cartao).to_have_attribute("aria-expanded", "true")
    verificar_acessibilidade(page, "painel do administrador")
    cartao.click()
    expect(page.get_by_text("Marina Pendente")).to_be_hidden()
    cartao.press("Space")
    expect(page.get_by_text("Marina Pendente")).to_be_visible()

    page.get_by_label("Ir para").fill("auditoria")
    expect(page.get_by_role("link", name="Trilha de auditoria")).to_be_visible()
    expect(page.get_by_role("link", name="Campi")).to_be_hidden()
    page.get_by_label("Ir para").fill("zzz")
    page.get_by_role("button", name="Limpar busca").click()
    expect(page.get_by_role("link", name="Campi")).to_be_visible()

    page.get_by_text("Recusar", exact=True).click()
    expect(page.get_by_role("button", name="Sim, recusar")).to_be_visible()
    page.get_by_role("button", name="Aprovar Marina Pendente").click()
    expect(page.get_by_text("Marina Pendente foi aprovado")).to_be_visible()
    expect(page.get_by_text("Nenhum professor aguardando aprovação.")).to_be_visible()


def test_painel_do_professor(site):
    page = site.page
    professor, segredo = criar_com_totp(criar_professor, nome="Paula Professora")
    primeira = criar_turma(professor, nome="1A")
    segunda = criar_turma(professor, nome="2B")
    criar_redacao_vencida(criar_aluno(primeira, nome="Ana Primeira"))
    criar_redacao_vencida(criar_aluno(segunda, nome="Bia Segunda"))
    criar_aluno(primeira, aprovado=False, nome="Dora Pendente")
    entrar(site, professor.email, SENHA, segredo)
    site("/painel/")
    verificar_acessibilidade(page, "painel do professor")

    expect(page.get_by_text("Ana Primeira", exact=True)).to_be_visible()
    page.get_by_role("group", name="Filtrar por turma").get_by_role("button", name="2B").click()
    expect(page.get_by_text("Ana Primeira", exact=True)).to_be_hidden()
    expect(page.get_by_text("Bia Segunda", exact=True)).to_be_visible()

    expect(page.get_by_text(segunda.codigo)).to_be_hidden()
    page.get_by_role("button", name="2B").last.click()
    expect(page.get_by_text(segunda.codigo)).to_be_visible()
    expect(page.get_by_text(primeira.codigo)).to_be_hidden()

    page.get_by_role("button", name="Pedido de entrada").click()
    page.get_by_role("button", name="Aprovar Dora Pendente em 1A").click()
    expect(page.get_by_text("Entrada aprovada.")).to_be_visible()


def test_painel_do_aluno(site):
    page = site.page
    turma = criar_turma()
    aluno = criar_aluno(turma)
    criar_atividade(turma.professor, turmas=[turma], tema="Tema aberto")
    for tema, notas in [("Antigo", (80, 80, 40, 80, 80)), ("Recente", (160, 160, 120, 160, 160))]:
        redacao = criar_redacao_vencida(
            aluno, criar_atividade(turma.professor, turmas=[turma], tema=tema)
        )
        encerrar_prazo(redacao.atividade)
        criar_correcao(
            redacao,
            **{f"nota_c{i}": nota for i, nota in enumerate(notas, 1)},
            concluida_em=timezone.now(),
        )
        redacao.status = "concluida"
        redacao.save(update_fields=["status"])
    entrar(site, aluno.email, SENHA)
    site("/painel/")
    verificar_acessibilidade(page, "painel do aluno")

    page.get_by_role("button", name="Corrigidas (2)").click()
    expect(page.get_by_text("Nota 760")).to_be_visible()
    expect(page.get_by_role("heading", name="Recente: por competência")).to_be_visible()
    page.get_by_role("button", name=re.compile("^360 .*Antigo")).click()
    expect(page.get_by_role("heading", name="Antigo: por competência")).to_be_visible()
    expect(page.get_by_role("heading", name="Recente: por competência")).to_be_hidden()

    page.get_by_text("Entrar em outra turma").click()
    page.get_by_label("Código da turma").fill("ZZZZZZZZ")
    page.get_by_role("button", name="Pedir entrada").click()
    expect(page.get_by_role("heading", name="Entrar numa turma")).to_be_visible()

    page.set_viewport_size({"width": 360, "height": 780})
    site("/painel/")
    sobra = page.evaluate(
        "document.documentElement.scrollWidth - document.documentElement.clientWidth"
    )
    assert sobra <= 0
