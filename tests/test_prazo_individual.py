"""Prazo estendido para um aluno (ADR 0058)."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from escriba.atividades import servicos as atividades
from escriba.atividades.models import PrazoIndividual
from escriba.correcao import servicos as correcao
from escriba.nucleo.models import Aviso, EventoAuditoria
from escriba.redacoes import servicos
from escriba.redacoes.models import Rascunho
from escriba.redacoes.servicos import ErroDeRegra

from .fabricas import (
    criar_aluno,
    criar_atividade,
    criar_professor,
    criar_turma,
    encerrar_prazo,
    vincular,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def cenario():
    professor = criar_professor()
    turma = criar_turma(professor)
    atividade = criar_atividade(professor, turmas=[turma], tema="Mobilidade urbana")
    encerrar_prazo(atividade)
    return {
        "professor": professor,
        "turma": turma,
        "atividade": atividade,
        "aluno": criar_aluno(turma),
        "colega": criar_aluno(turma),
    }


def _daqui_a(**delta):
    return timezone.now() + timedelta(**delta)


def _estender(c, prazo=None, aluno="aluno", professor=None):
    prazo = prazo or _daqui_a(days=2)
    servicos.estender_prazo(professor or c["professor"], c["atividade"], c[aluno].pk, prazo)
    return prazo


def test_so_o_aluno_com_prazo_estendido_envia(cenario):
    _estender(cenario)

    servicos.salvar_rascunho(cenario["aluno"], cenario["atividade"], "Começo")
    redacao = servicos.enviar(cenario["aluno"], cenario["atividade"], texto="Texto.")

    assert redacao.pk
    with pytest.raises(ErroDeRegra) as erro:
        servicos.enviar(cenario["colega"], cenario["atividade"], texto="Texto.")
    assert erro.value.codigo == "prazo_encerrado"


def test_correcao_espera_o_prazo_do_aluno(cenario):
    _estender(cenario)
    redacao = servicos.enviar(cenario["aluno"], cenario["atividade"], texto="Texto.")

    assert not servicos.pode_corrigir(cenario["professor"], redacao)
    assert servicos.pode_corrigir(cenario["professor"], redacao, _daqui_a(days=3))


def test_adiar_o_prazo_da_turma_nao_encurta_o_do_aluno(cenario):
    prazo = _estender(cenario)
    atividade = cenario["atividade"]

    atividade.prazo_em = _daqui_a(days=5)
    assert atividades.prazo_do_aluno(atividade, cenario["aluno"].pk) == atividade.prazo_em
    atividade.prazo_em = _daqui_a(days=1)
    assert atividades.prazo_do_aluno(atividade, cenario["aluno"].pk) == prazo


@pytest.mark.parametrize(
    ("delta", "codigo"),
    [(timedelta(minutes=-1), "prazo_no_passado"), (timedelta(0), "prazo_no_passado")],
)
def test_prazo_no_passado_e_recusado(cenario, delta, codigo):
    with pytest.raises(ErroDeRegra) as erro:
        _estender(cenario, timezone.now() + delta)
    assert erro.value.codigo == codigo


def test_prazo_antes_do_da_atividade_e_recusado(cenario):
    atividade = criar_atividade(cenario["professor"], turmas=[cenario["turma"]])
    with pytest.raises(ErroDeRegra) as erro:
        servicos.estender_prazo(
            cenario["professor"], atividade, cenario["aluno"].pk, _daqui_a(days=1)
        )
    assert erro.value.codigo == "prazo_antes_do_da_atividade"


def test_so_o_professor_da_turma_do_aluno_estende(cenario):
    outro = criar_professor()
    outra_turma = criar_turma(outro)
    de_fora = criar_aluno(outra_turma)

    for professor, aluno in ((outro, cenario["aluno"]), (cenario["professor"], de_fora)):
        with pytest.raises(ErroDeRegra) as erro:
            servicos.estender_prazo(professor, cenario["atividade"], aluno.pk, _daqui_a(days=1))
        assert erro.value.codigo == "sem_permissao"
    assert not PrazoIndividual.objects.exists()


def test_aluno_em_duas_turmas_de_professores_diferentes(cenario):
    """Só conta a turma que está na atividade (ADR 0049)."""
    outro = criar_professor()
    vincular(cenario["aluno"], criar_turma(outro))

    with pytest.raises(ErroDeRegra):
        _estender(cenario, professor=outro)
    _estender(cenario)


def test_nao_estende_depois_de_a_correcao_comecar(cenario):
    atividade = criar_atividade(cenario["professor"], turmas=[cenario["turma"]])
    redacao = servicos.enviar(cenario["aluno"], atividade, texto="Texto.")
    encerrar_prazo(atividade)
    redacao.refresh_from_db()
    correcao.salvar_notas(
        cenario["professor"],
        redacao,
        notas=dict.fromkeys(correcao.COMPETENCIAS, 120),
        comentario="",
    )

    with pytest.raises(ErroDeRegra) as erro:
        servicos.estender_prazo(
            cenario["professor"], atividade, cenario["aluno"].pk, _daqui_a(days=1)
        )
    assert erro.value.codigo == "correcao_iniciada"


def test_cancelar_volta_ao_prazo_da_atividade(cenario):
    _estender(cenario)

    atividades.remover_prazo_estendido(
        cenario["professor"], cenario["atividade"], cenario["aluno"].pk
    )

    with pytest.raises(ErroDeRegra):
        servicos.enviar(cenario["aluno"], cenario["atividade"], texto="Texto.")
    tipos = set(EventoAuditoria.objects.values_list("tipo", flat=True))
    assert {"prazo_individual_alterado", "prazo_individual_removido"} <= tipos
    assert Aviso.objects.filter(usuario_id=cenario["aluno"].pk).count() == 2


def test_fim_do_prazo_estendido_avisa_o_professor_uma_vez(cenario):
    prazo = _estender(cenario)
    atividades.avisar_prazos_encerrados()
    antes = Aviso.objects.filter(usuario_id=cenario["professor"].pk).count()

    for _ in range(2):
        atividades.avisar_prazos_encerrados(agora=prazo)

    novos = Aviso.objects.filter(usuario_id=cenario["professor"].pk)
    assert novos.count() == antes + 1
    assert cenario["aluno"].nome not in " ".join(a.texto for a in novos)


def test_expurgo_guarda_o_rascunho_de_quem_tem_prazo_estendido(cenario):
    antigo = _daqui_a(days=-40)
    atividade = cenario["atividade"]
    type(atividade).objects.filter(pk=atividade.pk).update(
        inicio_em=antigo - timedelta(days=1), prazo_em=antigo
    )
    for aluno in ("aluno", "colega"):
        Rascunho.objects.create(
            aluno=cenario[aluno], atividade=atividade, texto="x", salvo_em=antigo
        )
    PrazoIndividual.objects.create(
        atividade=atividade, aluno=cenario["aluno"], prazo_em=_daqui_a(days=-1)
    )

    assert servicos.expurgar_rascunhos() == 1
    assert Rascunho.objects.get().aluno == cenario["aluno"]


def test_dados_do_aluno_trazem_os_prazos_estendidos(cenario):
    _estender(cenario)
    dados, _arquivos = atividades.dados_do_usuario(cenario["aluno"].pk)
    assert dados["prazos_estendidos"][0]["tema"] == "Mobilidade urbana"


def test_telas(cenario, entrar, client):
    professor = entrar(cenario["professor"])
    url = reverse("redacoes:prazos", args=[cenario["atividade"].pk])
    prazo = timezone.localtime(_daqui_a(days=2)).strftime("%Y-%m-%dT%H:%M")

    resposta = professor.post(url, {"aluno": cenario["aluno"].pk, "prazo_em": prazo}, follow=True)

    assert resposta.status_code == 200
    assert "Cancelar extensão" in resposta.content.decode()

    aluno = entrar(cenario["aluno"])
    lista = aluno.get(reverse("redacoes:minhas_atividades")).content.decode()
    assert "(estendido para você)" in lista
    detalhe = aluno.get(
        reverse("atividades:atividade_detalhe", args=[cenario["atividade"].pk])
    ).content.decode()
    assert "Aberta" in detalhe
    assert aluno.get(reverse("redacoes:enviar", args=[cenario["atividade"].pk])).status_code == 200
