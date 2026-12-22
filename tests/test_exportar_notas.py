"""Exportação das notas em planilha (ADR 0056)."""

from io import BytesIO

import pytest
from django.urls import reverse
from openpyxl import load_workbook

from escriba.correcao import planilha
from escriba.nucleo.models import EventoAuditoria, TipoEvento

from .fabricas import (
    criar_aluno,
    criar_atividade,
    criar_professor,
    criar_redacao,
    criar_turma,
)
from .test_notas import concluir, vencer

pytestmark = pytest.mark.django_db


@pytest.fixture
def cenario():
    professor = criar_professor()
    turma = criar_turma(professor, nome="3A")
    outra = criar_turma(professor, nome="3B")
    alheia = criar_turma(criar_professor(), nome="Alheia")
    ana = criar_aluno(turma, nome="Ana", matricula="2026A1")
    caio = criar_aluno(outra, nome="Caio", matricula="2026C1")
    atividade = vencer(criar_atividade(professor, turmas=[turma, outra], tema="Tema um"), 5)
    concluir(ana, atividade, [120, 160, 200, 80, 40])
    concluir(caio, atividade, [40, 40, 40, 40, 40])
    # Ficam de fora: rascunho de correção (aguardando) e turma de outro professor.
    criar_redacao(criar_aluno(turma, nome="Sem Correcao"), atividade)
    de_fora = vencer(criar_atividade(alheia.professor, turmas=[alheia]), 5)
    concluir(criar_aluno(alheia, nome="De Fora"), de_fora, [200, 200, 200, 200, 200])
    return {
        "professor": professor,
        "turma": turma,
        "outra": outra,
        "alheia": alheia,
        "ana": ana,
        "atividade": atividade,
    }


def ler(resposta):
    folha = load_workbook(BytesIO(resposta.content)).active
    return [list(linha) for linha in folha.iter_rows(values_only=True)]


def exportar(entrar, cenario, *, turma=None, consulta=""):
    client = entrar(cenario["professor"])
    if turma is None:
        url = reverse("correcao:notas_geral")
    else:
        url = reverse("correcao:notas_turma", args=[turma.pk])
    return client.post(url + consulta)


def eventos():
    return list(EventoAuditoria.objects.filter(tipo=TipoEvento.NOTAS_EXPORTADAS))


def test_exporta_as_notas_corrigidas_das_turmas_do_professor(entrar, cenario):
    resposta = exportar(entrar, cenario)

    assert resposta.status_code == 200
    assert resposta["Content-Type"] == planilha.TIPO_DE_CONTEUDO
    assert resposta["Content-Disposition"].startswith('attachment; filename="escriba-notas-')
    assert "no-store" in resposta["Cache-Control"]
    cabecalho, *linhas = ler(resposta)
    assert cabecalho[:4] == ["Turma", "Aluno", "Matrícula", "Atividade"]
    assert cabecalho[-1] == "Nota final"
    assert [linha[:4] for linha in linhas] == [
        ["3A", "Ana", "2026A1", "Tema um"],
        ["3B", "Caio", "2026C1", "Tema um"],
    ]
    assert linhas[0][6:] == [120, 160, 200, 80, 40, 600]
    # Nada além do combinado: sem email nem texto da redação.
    assert len(cabecalho) == 12
    assert cenario["ana"].email not in str(linhas)


def test_exporta_so_a_turma_da_tela(entrar, cenario):
    _, *linhas = ler(exportar(entrar, cenario, turma=cenario["outra"]))
    assert [linha[1] for linha in linhas] == ["Caio"]


def test_turma_de_outro_professor_no_filtro_nao_e_aceita(entrar, cenario):
    alheia = cenario["alheia"].pk
    for consulta in (f"?turmas={alheia}", f"?turmas={cenario['turma'].pk}&turmas={alheia}"):
        assert exportar(entrar, cenario, consulta=consulta).status_code == 302
    assert not eventos()


def test_reescrita_nao_sai_na_planilha(entrar, cenario):
    reescrita = criar_redacao(cenario["ana"], cenario["atividade"], versao=2)
    reescrita.status = "concluida"
    reescrita.save(update_fields=["status"])
    _, *linhas = ler(exportar(entrar, cenario, turma=cenario["turma"]))
    assert [linha[-1] for linha in linhas] == [600]


def test_registra_um_evento_por_turma_so_com_ids(entrar, cenario):
    exportar(entrar, cenario)
    registrados = {(e.ator_id, e.alvo_tipo, e.alvo_id): e.dados for e in eventos()}
    professor = cenario["professor"].pk
    esperado = {"atividade_id": None, "quantidade": 1}
    assert registrados == {
        (professor, "contas.turma", cenario["turma"].pk): esperado,
        (professor, "contas.turma", cenario["outra"].pk): esperado,
    }


def test_sem_nota_no_recorte_nao_gera_arquivo_nem_evento(entrar, cenario):
    resposta = exportar(entrar, cenario, consulta="?de=2000-01-01&ate=2000-01-02")
    assert resposta.status_code == 302
    assert not eventos()


def test_filtro_invalido_volta_para_a_tela_sem_exportar(entrar, cenario):
    resposta = exportar(entrar, cenario, consulta="?de=2026-02-01&ate=2026-01-01")
    assert resposta.status_code == 302
    assert not eventos()


def test_botao_so_aparece_quando_ha_nota(entrar, cenario):
    client = entrar(cenario["professor"])
    url = reverse("correcao:notas_geral")
    assert "Exportar notas em planilha" in client.get(url).text
    assert (
        "Exportar notas em planilha" not in client.get(url + "?de=2000-01-01&ate=2000-01-02").text
    )


@pytest.mark.parametrize(
    "perigoso",
    [
        '=HYPERLINK("http://exemplo.test","x")',
        "+1+1",
        "-2",
        "@SUM(A1)",
        "  =1+1",
        "\t=1+1",
        "\uff1d1+1",
    ],
)
def test_texto_que_parece_formula_fica_como_texto(entrar, cenario, perigoso):
    cenario["ana"].nome = perigoso
    cenario["ana"].save(update_fields=["nome"])
    resposta = exportar(entrar, cenario, turma=cenario["turma"])
    celula = load_workbook(BytesIO(resposta.content)).active["B2"]
    assert celula.value == perigoso
    assert celula.data_type == "s"
    assert celula.quotePrefix


def test_caractere_de_controle_nao_quebra_o_arquivo(entrar, cenario):
    cenario["ana"].nome = "Ana\x0bMaria"
    cenario["ana"].save(update_fields=["nome"])
    _, linha = ler(exportar(entrar, cenario, turma=cenario["turma"]))
    assert linha[1] == "AnaMaria"
