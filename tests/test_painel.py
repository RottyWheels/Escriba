"""Os painéis interativos (ADR 0059): o que cada perfil vê e decide na página inicial."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from escriba.atividades.models import PrazoIndividual
from escriba.contas.models import VinculoTurma
from escriba.redacoes.models import Rascunho

from .fabricas import (
    ativar_mfa,
    criar_administrador,
    criar_aluno,
    criar_atividade,
    criar_correcao,
    criar_professor,
    criar_redacao,
    criar_redacao_vencida,
    criar_turma,
    encerrar_prazo,
    vincular,
)

pytestmark = pytest.mark.django_db
PAINEL = "contas:painel"


@pytest.fixture
def entrar(client):
    def _entrar(usuario):
        if usuario.perfil != "aluno":
            ativar_mfa(usuario)
        client.force_login(usuario)
        return client

    return _entrar


def concluida(redacao, notas=(120, 160, 80, 160, 120)):
    correcao = criar_correcao(
        redacao,
        **{f"nota_c{i}": nota for i, nota in enumerate(notas, 1)},
        concluida_em=timezone.now(),
    )
    redacao.status = "concluida"
    redacao.save(update_fields=["status"])
    return correcao


# --------------------------------------------------------------- professor
def test_professor_so_ve_para_corrigir_o_que_ja_pode_corrigir(entrar):
    professor = criar_professor()
    turma = criar_turma(professor)
    encerrada = criar_atividade(professor, turmas=[turma], tema="Encerrada")
    pronta = criar_redacao_vencida(criar_aluno(turma, nome="Ana Pronta"), encerrada)
    com_extensao = criar_redacao(criar_aluno(turma, nome="Bia Estendida"), encerrada)
    PrazoIndividual.objects.create(
        atividade=encerrada,
        aluno=com_extensao.aluno,
        prazo_em=timezone.now() + timedelta(days=2),
    )
    aberta = criar_atividade(professor, turmas=[turma], tema="Aberta")
    criar_redacao(criar_aluno(turma, nome="Caio Aberto"), aberta)
    criar_redacao_vencida()  # de outro professor

    resposta = entrar(professor).get(reverse(PAINEL))

    assert [r.pk for r in resposta.context["para_corrigir"]] == [pronta.pk]
    assert resposta.context["total_para_corrigir"] == 1
    assert resposta.context["aberto"] == "redacoes"


def test_professor_ve_entregas_por_turma_e_atividades_encerrando(entrar):
    professor = criar_professor()
    turma = criar_turma(professor)
    enviou, faltou = criar_aluno(turma), criar_aluno(turma)
    atividade = criar_atividade(
        professor, turmas=[turma], prazo_em=timezone.now() + timedelta(days=3)
    )
    criar_redacao(enviou, atividade)
    criar_turma(professor, nome="Sem atividade")

    resposta = entrar(professor).get(reverse(PAINEL))

    entregas = resposta.context["entregas"][turma.pk]
    assert (entregas["enviaram"], entregas["total"], entregas["percentual"]) == (1, 2, 50.0)
    assert [(i["atividade"].pk, i["faltam"]) for i in resposta.context["encerrando"]] == [
        (atividade.pk, 1)
    ]
    pagina = resposta.content.decode()
    assert "1 de 2 enviaram a última atividade" in pagina
    assert "1 ainda não enviou" in pagina
    assert "Nenhuma atividade iniciada." in pagina
    assert faltou.nome not in pagina  # o painel não diz quem falta


def test_professor_decide_o_pedido_sem_sair_do_painel(entrar):
    professor = criar_professor()
    turma = criar_turma(professor)
    aluno = criar_aluno(turma, aprovado=False)
    cliente = entrar(professor)
    assert cliente.get(reverse(PAINEL)).context["aberto"] == "pedidos"

    resposta = cliente.post(
        reverse("contas:turma_aprovar_aluno", args=[turma.pk, aluno.pk]), {"voltar": "painel"}
    )

    assert resposta["Location"] == reverse(PAINEL) + "?abrir=pedidos"
    assert VinculoTurma.objects.get(aluno=aluno).aprovada_em is not None


# ----------------------------------------------------------- administrador
def test_administrador_decide_o_professor_sem_sair_do_painel(entrar):
    professor = criar_professor(aprovado=False, nome="Marina Pendente")
    cliente = entrar(criar_administrador())
    resposta = cliente.get(reverse(PAINEL))
    assert resposta.context["aberto"] == "professores"
    assert "Marina Pendente" in resposta.content.decode()

    resposta = cliente.post(
        reverse("contas:professor_aprovar", args=[professor.pk]), {"voltar": "painel"}
    )

    assert resposta["Location"] == reverse(PAINEL) + "?abrir=professores"
    professor.refresh_from_db()
    assert professor.professor_aprovado_em is not None
    # Continua no bloco pedido, mesmo já vazio.
    assert cliente.get(resposta["Location"]).context["aberto"] == "professores"


def test_administrador_ve_as_contagens(entrar):
    turma = criar_turma()
    criar_aluno(turma)
    contexto = entrar(criar_administrador()).get(reverse(PAINEL)).context
    assert (contexto["total_professores"], contexto["total_alunos"]) == (1, 1)
    assert (contexto["total_turmas"], contexto["total_campi"]) == (1, 1)
    assert contexto["decisoes"] == 0
    assert contexto["aberto"] == ""


# ------------------------------------------------------------------- aluno
def test_aluno_ve_a_proxima_entrega_e_as_redacoes_por_situacao(entrar):
    turma = criar_turma()
    professor = turma.professor
    aluno = criar_aluno(turma)
    agora = timezone.now()
    criar_atividade(professor, turmas=[turma], tema="Depois", prazo_em=agora + timedelta(days=9))
    proxima = criar_atividade(
        professor, turmas=[turma], tema="Primeiro", prazo_em=agora + timedelta(days=3)
    )
    Rascunho.objects.create(aluno=aluno, atividade=proxima, texto="começo", salvo_em=agora)
    enviada = criar_redacao(aluno, criar_atividade(professor, turmas=[turma], tema="Enviada"))
    corrigida = criar_redacao(aluno, criar_atividade(professor, turmas=[turma], tema="Corrigida"))
    encerrar_prazo(corrigida.atividade)
    concluida(corrigida)

    resposta = entrar(aluno).get(reverse(PAINEL))

    contexto = resposta.context
    assert contexto["proxima"]["atividade"].tema == "Primeiro"
    assert contexto["proxima"]["dias"] == 3
    assert [i["atividade"].tema for i in contexto["para_fazer"]] == ["Primeiro", "Depois"]
    assert [r.pk for r in contexto["em_correcao"]] == [enviada.pk]
    assert [(r.pk, r.nota) for r in contexto["corrigidas"]] == [(corrigida.pk, 640)]
    pagina = resposta.content.decode()
    assert "Continuar rascunho" in pagina
    assert "de 1000 em Corrigida" in pagina


def test_aluno_ve_a_competencia_mais_fraca_de_cada_redacao(entrar):
    turma = criar_turma()
    aluno = criar_aluno(turma)
    for notas in [(120, 160, 80, 160, 120), (120, 120, 120, 120, 120)]:
        redacao = criar_redacao(aluno, criar_atividade(turma.professor, turmas=[turma]))
        encerrar_prazo(redacao.atividade)
        concluida(redacao, notas)

    resposta = entrar(aluno).get(reverse(PAINEL))
    barras = resposta.context["barras"]

    # Só a mais fraca tem cor própria (ADR 0073).
    assert resposta.content.decode().count('class="competencias__fraca"') == 1
    fracas = [[c["mais_fraca"] for c in b["por_competencia"]] for b in barras]
    assert fracas == [[False, False, True, False, False], [False] * 5]
    assert barras[0]["topo"] == 36


def test_aluno_sem_nada_ainda(entrar):
    resposta = entrar(criar_aluno()).get(reverse(PAINEL))
    assert resposta.context["proxima"] is None
    assert resposta.context["barras"] == []
    assert "Você ainda não está em nenhuma turma." in resposta.content.decode()


def test_aluno_nao_ve_redacao_nem_nota_de_colega(entrar):
    turma = criar_turma()
    colega = criar_aluno(turma)
    redacao = criar_redacao(colega, criar_atividade(turma.professor, turmas=[turma]))
    encerrar_prazo(redacao.atividade)
    concluida(redacao)
    outro = criar_aluno()
    vincular(outro, turma)

    contexto = entrar(outro).get(reverse(PAINEL)).context

    assert contexto["corrigidas"] == []
    assert contexto["barras"] == []


@pytest.mark.parametrize(
    "fabrica", [criar_aluno, criar_professor, criar_administrador], ids=lambda f: f.__name__
)
def test_titulo_do_painel_e_o_nome_da_tela(entrar, fabrica):
    pagina = entrar(fabrica()).get(reverse(PAINEL)).content.decode()
    assert '<h1 class="titulo-1">Painel</h1>' in pagina
