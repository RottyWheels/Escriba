"""Telas de notas (ADR 0072): o gráfico, o filtro de marcações e a tabela de alunos."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import expect
from tests.fabricas import (
    SENHA,
    criar_aluno,
    criar_atividade,
    criar_professor,
    criar_redacao,
    criar_turma,
    tipo,
)

from escriba.correcao import servicos

from .conftest import criar_com_totp, entrar, verificar_acessibilidade

pytestmark = pytest.mark.django_db(transaction=True, serialized_rollback=True)

TEXTO = (
    "A escola pública precisa de conexão estável. Instalar internet não basta, porque sem "
    "formação o equipamento vira enfeite. Além disso, também a desigualdade continua em casa."
)


def _corrigir(professor, redacao, notas):
    for codigo, trecho in (("ortografia", "estável"), ("repeticao", "Além disso, também")):
        inicio = TEXTO.index(trecho)
        servicos.marcar_trecho(
            professor,
            redacao,
            tipo=tipo(codigo),
            inicio=inicio,
            fim=inicio + len(trecho),
            comentario=f"Comentário sobre {trecho}.",
        )
    servicos.salvar_notas(
        professor,
        redacao,
        notas=dict(zip(servicos.COMPETENCIAS, notas, strict=True)),
        comentario="Bom avanço na argumentação.",
    )
    servicos.concluir(professor, redacao)
    return redacao


@pytest.fixture
def cenario():
    professor, segredo = criar_com_totp(criar_professor)
    turma = criar_turma(professor, nome="3A")
    ana = criar_aluno(turma, nome="Ana Souza")
    bruno = criar_aluno(turma, nome="Bruno Lima")
    redacoes = []
    for i, (tema, notas_ana, notas_bruno) in enumerate(
        [
            ("Acesso à cultura", [120, 120, 80, 120, 80], [80, 80, 80, 120, 40]),
            ("Saúde na escola", [160, 160, 120, 120, 80], [120, 80, 120, 80, 80]),
            ("Inclusão digital", [160, 200, 160, 120, 80], [160, 120, 120, 120, 80]),
        ]
    ):
        atividade = criar_atividade(professor, turmas=[turma], tema=tema)
        textos = [criar_redacao(aluno, atividade, texto=TEXTO) for aluno in (ana, bruno)]
        # A correção só abre depois do prazo.
        atividade.inicio_em = timezone.now() - timedelta(days=90)
        atividade.prazo_em = timezone.now() - timedelta(days=60 - 20 * i)
        atividade.save()
        redacoes.append(_corrigir(professor, textos[0], notas_ana))
        _corrigir(professor, textos[1], notas_bruno)
    return {"professor": professor, "segredo": segredo, "ana": ana, "redacoes": redacoes}


def test_aluno_usa_o_grafico_e_filtra_as_marcacoes(site, cenario):
    entrar(site, cenario["ana"].email, SENHA)
    page = site(reverse("correcao:minha_evolucao"))
    pontos = page.locator("[data-ponto]")
    expect(pontos).to_have_count(3)
    expect(page.locator(".grafico__detalhe:visible")).to_contain_text("Inclusão digital")
    pontos.first.focus()
    page.keyboard.press("Enter")
    expect(page.locator(".grafico__detalhe:visible")).to_contain_text("Acesso à cultura")
    verificar_acessibilidade(page, "evolução do aluno")

    site(reverse("correcao:resultado", args=[cenario["redacoes"][-1].pk]))
    comentarios = page.locator(".comentario:visible")
    expect(comentarios).to_have_count(2)
    page.get_by_role("button", name="Repetição (1)").click()
    expect(comentarios).to_have_count(1)
    expect(page.locator("mark.apagada")).to_have_count(1)
    verificar_acessibilidade(page, "resultado com filtro")


def test_professor_busca_e_ordena_os_alunos(site, cenario):
    professor = cenario["professor"]
    entrar(site, professor.email, SENHA, cenario["segredo"])
    page = site(reverse("correcao:notas_geral"))
    linhas = page.locator("[data-alunos] tbody tr:visible")
    expect(linhas).to_have_count(0)  # na visão geral não há nomes de alunos
    page.get_by_role("link", name="3A").first.click()
    expect(linhas).to_have_count(2)
    page.locator("[data-alunos] th").get_by_role("button", name="Média").click()
    expect(linhas.first).to_contain_text("Bruno Lima")
    page.get_by_label("Buscar aluno").fill("ana")
    expect(linhas).to_have_count(1)
    verificar_acessibilidade(page, "notas da turma")
