"""Painel de evolução do aluno (ADR 0045)."""

import pytest
from django.urls import reverse
from django.utils import timezone

from escriba.correcao import estatisticas

from .fabricas import criar_aluno, criar_atividade, criar_professor, criar_turma
from .test_notas import concluir, vencer

pytestmark = pytest.mark.django_db


@pytest.fixture
def cenario():
    professor = criar_professor()
    turma = criar_turma(professor)
    ana, bia = criar_aluno(turma, nome="Ana"), criar_aluno(turma, nome="Bia")
    a1 = vencer(criar_atividade(professor, turmas=[turma], tema="Tema um"), 20)
    a2 = vencer(criar_atividade(professor, turmas=[turma], tema="Tema dois"), 10)
    a3 = vencer(criar_atividade(professor, turmas=[turma], tema="Tema tres"), 3)
    return {"ana": ana, "bia": bia, "a1": a1, "a2": a2, "a3": a3}


def test_sem_correcao_concluida_nao_ha_dados(cenario):
    assert estatisticas.evolucao_do_aluno(cenario["ana"]) == {"sem_dados": True}


def test_evolucao_ordena_por_prazo_e_calcula_variacoes(cenario):
    ana = cenario["ana"]
    concluir(ana, cenario["a2"], [160, 160, 160, 160, 160])  # 800, enviada antes na lista
    concluir(ana, cenario["a1"], [120, 120, 120, 120, 120])  # 600
    concluir(ana, cenario["a3"], [160, 160, 120, 160, 120])  # 720
    dados = estatisticas.evolucao_do_aluno(ana)
    assert [r["final"] for r in dados["redacoes"]] == [600, 800, 720]
    assert [r["variacao"] for r in dados["redacoes"]] == [None, 200, -80]
    assert [r["sinal"] for r in dados["redacoes"]] == [None, "subiu", "caiu"]
    resumo = dados["resumo"]
    assert (resumo["quantidade"], resumo["ultima"], resumo["maior"], resumo["menor"]) == (
        3,
        720,
        800,
        600,
    )
    assert resumo["variacao_total"] == 120
    assert resumo["sinal_total"] == "subiu"
    assert resumo["tendencia"] == "caiu"
    c3 = dados["competencias"][2]
    assert (c3["primeira"], c3["ultima"], c3["variacao"], c3["sinal"]) == (120, 120, 0, "estavel")
    assert dados["mais_fraca_agora"]["nota"] == 120


def test_uma_correcao_so_nao_tem_variacao(cenario):
    concluir(cenario["ana"], cenario["a1"], [120] * 5)
    dados = estatisticas.evolucao_do_aluno(cenario["ana"])
    assert dados["uma_so"]
    assert dados["resumo"]["variacao_total"] is None
    assert dados["mais_fraca_agora"] is None
    assert dados["competencias"][0]["sinal"] is None


def test_nao_inclui_notas_de_outro_aluno_nem_correcao_nao_concluida(cenario):
    concluir(cenario["bia"], cenario["a1"], [200] * 5)
    assert estatisticas.evolucao_do_aluno(cenario["ana"])["sem_dados"]
    # Redação enviada e ainda sem correção concluída não conta.
    from .fabricas import criar_redacao

    criar_redacao(cenario["ana"], cenario["a2"])
    assert estatisticas.evolucao_do_aluno(cenario["ana"])["sem_dados"]


def test_tela_mostra_as_notas_do_proprio_aluno(client, cenario):
    concluir(cenario["ana"], cenario["a1"], [120] * 5)
    concluir(cenario["ana"], cenario["a2"], [160] * 5)
    concluir(cenario["bia"], cenario["a1"], [200] * 5)
    client.force_login(cenario["ana"])
    resposta = client.get(reverse("correcao:minha_evolucao"))
    html = resposta.content.decode()
    assert resposta.status_code == 200
    assert "Subiu 200" in html
    assert "Tema um" in html
    assert "Tema dois" in html
    assert "Bia" not in html


def test_tela_vazia_explica_o_que_falta(client, cenario):
    client.force_login(cenario["ana"])
    html = client.get(reverse("correcao:minha_evolucao")).content.decode()
    assert "ainda não tem redação corrigida" in html


def test_linha_do_tempo_so_com_dois_pontos_ou_mais():
    agora = timezone.now()
    assert estatisticas.linha_do_tempo([]) is None
    assert estatisticas.linha_do_tempo([{"data": agora, "valor": 600}]) is None
    grafico = estatisticas.linha_do_tempo(
        [{"data": agora, "valor": valor} for valor in (0, 500, 1000)]
    )
    assert [(p["x"], p["y"]) for p in grafico["pontos"]] == [
        ("4.00%", "96.00%"),
        ("50.00%", "50.00%"),
        ("96.00%", "4.00%"),
    ]
    assert len(grafico["segmentos"]) == 2
    assert grafico["media"] == 500


def test_blocos_de_40_pontos_enchem_a_partir_da_metade():
    assert estatisticas.blocos(0) == [False] * 5
    assert estatisticas.blocos(133) == [True, True, True, False, False]
    assert estatisticas.blocos(200) == [True] * 5


@pytest.mark.parametrize(("corrigidas", "com_aviso"), [(1, True), (2, False)])
def test_aviso_no_lugar_do_grafico_de_linha(entrar, cenario, corrigidas, com_aviso):
    ana = cenario["ana"]
    for atividade in (cenario["a1"], cenario["a2"])[:corrigidas]:
        concluir(ana, atividade, [120] * 5)
    professor = cenario["a1"].autor
    telas = (
        (ana, "correcao:minha_evolucao", "O gráfico aparece a partir da segunda redação"),
        (professor, "correcao:notas_geral", "O gráfico aparece quando houver correção"),
    )
    for pessoa, rota, aviso in telas:
        html = entrar(pessoa).get(reverse(rota)).content.decode()
        assert (aviso in html) is com_aviso
        assert ("data-grafico" in html) is not com_aviso
