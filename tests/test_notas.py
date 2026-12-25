"""Painel de notas do professor (ADR 0044): contas das estatísticas e telas."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from escriba.atividades.models import Atividade
from escriba.correcao import estatisticas

from .fabricas import (
    criar_aluno,
    criar_atividade,
    criar_correcao,
    criar_professor,
    criar_redacao,
    criar_turma,
    encerrar_prazo,
)

pytestmark = pytest.mark.django_db


def vencer(atividade, dias):
    """Prazo encerrado há `dias` dias (o início vem antes, como exige o banco)."""
    agora = timezone.now()
    Atividade.objects.filter(pk=atividade.pk).update(
        inicio_em=agora - timedelta(days=dias + 10), prazo_em=agora - timedelta(days=dias)
    )
    atividade.refresh_from_db()
    return atividade


def concluir(aluno, atividade, notas, *, quando=None):
    """Redação com a correção já concluída, gravada direto no banco."""
    redacao = criar_redacao(aluno, atividade)
    redacao.status = "concluida"
    redacao.save(update_fields=["status"])
    campos = {f"nota_c{i}": nota for i, nota in enumerate(notas, 1)}
    return criar_correcao(redacao, concluida_em=quando or timezone.now(), **campos)


@pytest.fixture
def cenario():
    professor = criar_professor()
    turma = criar_turma(professor, nome="3A")
    outra = criar_turma(professor, nome="3B")
    ana, bia = criar_aluno(turma, nome="Ana"), criar_aluno(turma, nome="Bia")
    caio = criar_aluno(outra, nome="Caio")
    primeira = vencer(criar_atividade(professor, turmas=[turma, outra], tema="Tema um"), 10)
    segunda = vencer(criar_atividade(professor, turmas=[turma, outra], tema="Tema dois"), 3)
    concluir(ana, primeira, [120, 120, 120, 120, 120])  # 600
    concluir(ana, segunda, [160, 160, 160, 160, 160])  # 800
    concluir(bia, primeira, [200, 200, 200, 200, 200])  # 1000
    concluir(bia, segunda, [160, 160, 160, 160, 120])  # 760
    concluir(caio, primeira, [0, 40, 80, 40, 0])  # 160
    criar_redacao(caio, segunda)  # aguardando
    return {
        "professor": professor,
        "turma": turma,
        "outra": outra,
        "primeira": primeira,
        "segunda": segunda,
    }


def painel(professor, turmas, **filtro):
    return estatisticas.painel(
        professor, estatisticas.Filtro(turmas=[t.pk for t in turmas], **filtro), turmas
    )


# ------------------------------------------------------------ contas puras
def test_resumo_de_lista_vazia_e_nulo():
    assert estatisticas.resumo([]) is None


def test_resumo_calcula_media_mediana_maior_e_menor():
    assert estatisticas.resumo([600, 800, 1000, 760]) == {
        "quantidade": 4,
        "media": 790.0,
        "mediana": 780.0,
        "maior": 1000,
        "menor": 600,
    }


def test_distribuicao_poe_cada_nota_na_sua_faixa():
    faixas = estatisticas.distribuicao([0, 200, 201, 600, 601, 1000])
    assert [f["quantidade"] for f in faixas] == [2, 1, 1, 1, 1]
    assert estatisticas.distribuicao([]) == [
        {"inicio": i, "fim": f, "quantidade": 0, "percentual": 0, "altura": 0, "topo": 100}
        for i, f in estatisticas.FAIXAS
    ]
    # A faixa mais cheia ocupa a altura toda do desenho.
    assert [f["altura"] for f in faixas] == [100, 50, 50, 50, 50]


@pytest.mark.parametrize(
    ("notas", "esperado"),
    [
        ([], None),
        ([500], None),
        ([400, 600], "subiu"),
        ([600, 400], "caiu"),
        ([400, 400], "estavel"),
    ],
)
def test_tendencia_compara_as_duas_ultimas(notas, esperado):
    assert estatisticas.tendencia(notas) == esperado


# ------------------------------------------------------------ com o banco
def test_painel_da_turma(cenario):
    dados = painel(cenario["professor"], [cenario["turma"]])
    assert dados["resumo"]["quantidade"] == 4
    assert dados["resumo"]["media"] == 790.0
    assert [a["tema"] for a in dados["atividades"]] == ["Tema um", "Tema dois"]
    assert [a["media"] for a in dados["atividades"]] == [800.0, 780.0]
    ana, bia = dados["alunos"]
    assert (ana["nome"], ana["media"], ana["ultima"], ana["tendencia"]) == (
        "Ana",
        700.0,
        800,
        "subiu",
    )
    assert (bia["nome"], bia["tendencia"], bia["colunas"]) == ("Bia", "caiu", [1000, 760])


def test_competencia_mais_fraca_e_marcada(cenario):
    competencias = painel(cenario["professor"], [cenario["turma"]])["competencias"]
    assert [c["media"] for c in competencias] == [160.0, 160.0, 160.0, 160.0, 150.0]
    assert [c["mais_fraca"] for c in competencias] == [False] * 4 + [True]


def test_sem_competencia_mais_fraca_quando_todas_iguais():
    professor = criar_professor()
    turma = criar_turma(professor)
    atividade = encerrar_prazo(criar_atividade(professor, turmas=[turma]))
    concluir(criar_aluno(turma), atividade, [120] * 5)
    competencias = painel(professor, [turma])["competencias"]
    assert not any(c["mais_fraca"] for c in competencias)


def test_rascunho_e_aguardando_nao_entram_nas_notas(cenario):
    professor, turma = cenario["professor"], cenario["turma"]
    aluno = criar_aluno(turma, nome="Davi")
    rascunho = criar_correcao(criar_redacao(aluno, cenario["segunda"]), nota_c1=200)
    assert rascunho.concluida_em is None
    dados = painel(professor, [turma])
    assert dados["resumo"]["quantidade"] == 4
    assert [t["em_correcao"] for t in dados["turmas"]] == [1]


def test_andamento_conta_o_que_falta_corrigir(cenario):
    dados = painel(cenario["professor"], [cenario["turma"], cenario["outra"]])
    por_nome = {t["nome"]: t for t in dados["turmas"]}
    assert por_nome["3B"]["aguardando"] == 1
    assert por_nome["3B"]["corrigidas"] == 1
    assert por_nome["3A"]["aguardando"] == 0


def test_filtro_por_atividade(cenario):
    dados = painel(cenario["professor"], [cenario["turma"]], atividade=cenario["primeira"].pk)
    assert dados["resumo"]["quantidade"] == 2
    assert dados["resumo"]["media"] == 800.0


def test_filtro_por_periodo_inclui_o_dia_final(cenario):
    professor, turma = cenario["professor"], cenario["turma"]
    antiga = timezone.now() - timedelta(days=40)
    aluno = criar_aluno(turma, nome="Eva")
    concluir(aluno, cenario["primeira"], [40] * 5, quando=antiga)
    dia = timezone.localdate(antiga)
    so_a_antiga = painel(professor, [turma], de=dia, ate=dia)
    assert so_a_antiga["resumo"]["quantidade"] == 1
    assert so_a_antiga["resumo"]["media"] == 200.0
    recentes = painel(professor, [turma], de=dia + timedelta(days=1))
    assert recentes["resumo"]["quantidade"] == 4
    assert painel(professor, [turma], ate=dia - timedelta(days=1))["sem_dados"]


def test_turma_sem_correcao_concluida_aparece_vazia():
    professor = criar_professor()
    turma = criar_turma(professor)
    dados = painel(professor, [turma])
    assert dados["sem_dados"]
    assert dados["resumo"] is None
    assert dados["turmas"][0]["media"] is None


def test_professor_nao_conta_notas_de_turma_alheia(cenario):
    outro = criar_professor()
    turma = criar_turma(outro)
    dados = painel(outro, [turma])
    assert dados["sem_dados"]
    assert estatisticas.linhas(outro, estatisticas.Filtro(turmas=[cenario["turma"].pk])) == []
    assert estatisticas.atividades_do_professor(outro) == []


def test_atividades_do_filtro_vem_da_mais_recente(cenario):
    atividades = estatisticas.atividades_do_professor(cenario["professor"])
    assert [tema for _id, tema in atividades] == ["Tema dois", "Tema um"]
    so_3b = estatisticas.atividades_do_professor(cenario["professor"], [cenario["outra"].pk])
    assert len(so_3b) == 2


# ------------------------------------------------------------------ telas
def test_tela_da_turma_mostra_notas_e_tabelas(entrar, cenario):
    resposta = entrar(cenario["professor"]).get(
        reverse("correcao:notas_turma", args=[cenario["turma"].pk])
    )
    html = resposta.content.decode()
    assert resposta.status_code == 200
    assert "Notas da turma 3A" in html
    assert "790,0</dd>" in html
    for nome in ("Ana", "Bia", "Tema um", "Tema dois"):
        assert nome in html
    assert "Caio" not in html
    # as tabelas têm legenda e a barra não é lida (ADR 0072)
    assert html.count("<caption") >= 2
    assert 'aria-hidden="true" focusable="false"' in html
    assert "style=" not in html.split("<main", 1)[1]
    assert "competência 5" in html.lower()
    assert "mais fraca" in html
    # a tabela de alunos colore a nota e o gráfico tem um ponto por atividade
    assert "calor-" in html
    assert html.count('data-ponto="') == 2


def test_tela_geral_compara_as_turmas(entrar, cenario):
    html = entrar(cenario["professor"]).get(reverse("correcao:notas_geral")).content.decode()
    assert "Comparação entre turmas" in html
    assert "3A" in html
    assert "3B" in html
    assert reverse("correcao:notas_turma", args=[cenario["turma"].pk]) in html


def test_tela_geral_deixa_arquivadas_de_fora_ate_pedir(entrar, cenario):
    professor = cenario["professor"]
    arquivada = criar_turma(professor, nome="1Z", arquivada=True)
    cliente = entrar(professor)
    url = reverse("correcao:notas_geral")
    assert (
        reverse("correcao:notas_turma", args=[arquivada.pk])
        not in cliente.get(url).content.decode()
    )
    com = cliente.get(url, {"arquivadas": "on"}).content.decode()
    assert reverse("correcao:notas_turma", args=[arquivada.pk]) in com


def test_tela_geral_filtra_por_turma_escolhida(entrar, cenario):
    html = (
        entrar(cenario["professor"])
        .get(reverse("correcao:notas_geral"), {"turmas": [cenario["outra"].pk]})
        .content.decode()
    )
    assert "160,0</dd>" in html
    assert "Comparação entre turmas" not in html


def test_filtro_invalido_mostra_erro_e_nenhum_dado(entrar, cenario):
    url = reverse("correcao:notas_turma", args=[cenario["turma"].pk])
    cliente = entrar(cenario["professor"])
    html = cliente.get(url, {"atividade": "999999"}).content.decode()
    assert "Corrija os filtros" in html
    assert "ladrilhos-notas" not in html
    html = cliente.get(url, {"de": "2026-12-10", "ate": "2026-12-01"}).content.decode()
    assert "não pode ser anterior" in html
    assert "Corrija os filtros" in html
    assert "Corrija os filtros" in cliente.get(url, {"de": "ontem"}).content.decode()


def test_atividade_de_outro_professor_nao_serve_de_filtro(entrar, cenario):
    outro = criar_professor()
    alheia = encerrar_prazo(criar_atividade(outro, turmas=[criar_turma(outro)]))
    url = reverse("correcao:notas_turma", args=[cenario["turma"].pk])
    html = entrar(cenario["professor"]).get(url, {"atividade": alheia.pk}).content.decode()
    assert "Corrija os filtros" in html


def test_sem_correcoes_mostra_orientacao(entrar):
    professor = criar_professor()
    turma = criar_turma(professor)
    html = entrar(professor).get(reverse("correcao:notas_turma", args=[turma.pk])).content.decode()
    assert "Ainda não há correções concluídas" in html


def test_geral_sem_turmas_avisa(entrar):
    html = entrar(criar_professor()).get(reverse("correcao:notas_geral")).content.decode()
    assert "Você ainda não tem turmas" in html


def test_ver_o_painel_nao_grava_auditoria(entrar, cenario):
    from escriba.nucleo.models import EventoAuditoria

    cliente = entrar(cenario["professor"])
    antes = EventoAuditoria.objects.count()
    cliente.get(reverse("correcao:notas_geral"))
    cliente.get(reverse("correcao:notas_turma", args=[cenario["turma"].pk]))
    assert EventoAuditoria.objects.count() == antes
