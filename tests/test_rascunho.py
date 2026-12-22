"""Rascunho automático da redação (ADR 0050)."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from escriba.atividades.models import Atividade
from escriba.redacoes import servicos
from escriba.redacoes.models import TAMANHO_MAXIMO_TEXTO, Rascunho, Redacao, Status
from escriba.redacoes.servicos import ErroDeRegra

from .fabricas import (
    criar_aluno,
    criar_atividade,
    criar_professor,
    criar_redacao,
    criar_turma,
    encerrar_prazo,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def cenario():
    professor = criar_professor()
    turma = criar_turma(professor)
    atividade = criar_atividade(professor, turmas=[turma], tema="Mobilidade urbana")
    return {"turma": turma, "atividade": atividade, "aluno": criar_aluno(turma)}


def _url(nome, cenario):
    return reverse(f"redacoes:{nome}", args=[cenario["atividade"].pk])


def _salvar(cliente, cenario, texto, **extra):
    return cliente.post(
        _url("rascunho", cenario),
        {"texto": texto, **extra},
        headers={"accept": "application/json"},
    )


def test_salva_e_atualiza_um_rascunho_sem_enviar(entrar, cenario):
    cliente = entrar(cenario["aluno"])
    assert _salvar(cliente, cenario, "Primeira linha\r\n").json()["salvo_em"]
    _salvar(cliente, cenario, "Primeira linha\r\nsegunda ")
    # As quebras viram \n e o espaço do fim fica, para continuar de onde parou.
    assert Rascunho.objects.get().texto == "Primeira linha\nsegunda "
    assert not Redacao.objects.exists()


def test_tela_de_envio_recupera_o_rascunho_e_avisa(entrar, cenario):
    servicos.salvar_rascunho(cenario["aluno"], cenario["atividade"], "Texto pela metade")
    cliente = entrar(cenario["aluno"])
    pagina = cliente.get(_url("enviar", cenario)).content.decode()
    assert "Texto pela metade</textarea>" in pagina
    assert "Rascunho ainda não enviado" in pagina
    lista = cliente.get(reverse("redacoes:minhas_atividades")).content.decode()
    assert "Há um rascunho ainda não enviado." in lista


def test_rascunho_de_edicao_nao_muda_o_envio_e_pode_ser_descartado(entrar, cenario):
    servicos.enviar(cenario["aluno"], cenario["atividade"], texto="Versão enviada")
    cliente = entrar(cenario["aluno"])
    _salvar(cliente, cenario, "Versão nova")
    assert Redacao.objects.get().texto == "Versão enviada"
    assert "Versão nova</textarea>" in cliente.get(_url("enviar", cenario)).content.decode()

    cliente.post(_url("descartar_rascunho", cenario))
    assert not Rascunho.objects.exists()
    assert "Versão enviada</textarea>" in cliente.get(_url("enviar", cenario)).content.decode()


@pytest.mark.parametrize("texto", ["", "  \n ", "Versão enviada\r\n"])
def test_texto_vazio_ou_igual_ao_enviado_apaga_o_rascunho(entrar, cenario, texto):
    servicos.enviar(cenario["aluno"], cenario["atividade"], texto="Versão enviada")
    cliente = entrar(cenario["aluno"])
    _salvar(cliente, cenario, "Outra")
    assert _salvar(cliente, cenario, texto).json() == {"salvo_em": None}
    assert not Rascunho.objects.exists()


def test_enviar_apaga_o_rascunho(cenario):
    servicos.salvar_rascunho(cenario["aluno"], cenario["atividade"], "Rascunho")
    servicos.enviar(cenario["aluno"], cenario["atividade"], texto="Final")
    assert not Rascunho.objects.exists()


def test_copia_atrasada_do_texto_enviado_nao_conta_como_pendente(cenario):
    """Um salvamento pode cruzar com o primeiro envio."""
    redacao = servicos.enviar(cenario["aluno"], cenario["atividade"], texto="Final")
    Rascunho.objects.create(
        aluno=cenario["aluno"],
        atividade=cenario["atividade"],
        texto="Final\n",
        salvo_em=timezone.now(),
    )
    assert servicos.rascunho_pendente(cenario["aluno"], cenario["atividade"], redacao) is None


def test_recusa_depois_do_prazo_ou_da_correcao(entrar, cenario):
    cliente = entrar(cenario["aluno"])
    criar_redacao(cenario["aluno"], cenario["atividade"], status=Status.EM_CORRECAO)
    assert _salvar(cliente, cenario, "tarde").status_code == 403
    with pytest.raises(ErroDeRegra) as erro:
        servicos.salvar_rascunho(cenario["aluno"], cenario["atividade"], "tarde")
    assert erro.value.codigo == "correcao_iniciada"
    encerrar_prazo(cenario["atividade"])
    cenario["atividade"].refresh_from_db()
    with pytest.raises(ErroDeRegra) as erro:
        servicos.salvar_rascunho(cenario["aluno"], cenario["atividade"], "tarde")
    assert erro.value.codigo == "prazo_encerrado"
    assert not Rascunho.objects.exists()


def test_recusa_texto_longo_demais(entrar, cenario):
    resposta = _salvar(entrar(cenario["aluno"]), cenario, "a" * (TAMANHO_MAXIMO_TEXTO + 1))
    assert resposta.status_code == 400
    assert "caracteres" in resposta.json()["erro"]


def test_outra_conta_no_mesmo_navegador_nao_grava_o_texto(entrar, cenario):
    outro = criar_aluno(cenario["turma"])
    resposta = _salvar(entrar(outro), cenario, "do colega", autor=str(cenario["aluno"].pk))
    assert resposta.status_code == 403
    assert not Rascunho.objects.exists()


def test_sem_javascript_o_botao_salva_e_volta_para_o_envio(entrar, cenario):
    resposta = entrar(cenario["aluno"]).post(
        _url("rascunho", cenario), {"formato": "texto", "texto": "Sem JS"}, follow=True
    )
    assert resposta.redirect_chain == [(_url("enviar", cenario), 302)]
    assert "Rascunho salvo. A redação ainda não foi enviada." in resposta.content.decode()


def test_expurgo_apaga_so_os_vencidos_ha_mais_de_30_dias(cenario):
    servicos.salvar_rascunho(cenario["aluno"], cenario["atividade"], "texto")

    def encerrada_ha(dias):
        agora = timezone.now()
        Atividade.objects.filter(pk=cenario["atividade"].pk).update(
            inicio_em=agora - timedelta(days=dias + 10), prazo_em=agora - timedelta(days=dias)
        )
        Rascunho.objects.update(salvo_em=agora - timedelta(days=dias + 1))

    encerrada_ha(29)
    call_command("expurgar_rascunhos")
    assert Rascunho.objects.exists()

    encerrada_ha(31)
    call_command("expurgar_rascunhos", "--dry-run")
    assert Rascunho.objects.exists()
    call_command("expurgar_rascunhos")
    assert not Rascunho.objects.exists()


def test_rascunho_sai_com_a_conta_e_entra_na_exportacao(cenario):
    servicos.salvar_rascunho(cenario["aluno"], cenario["atividade"], "meu texto")
    (item,) = servicos.rascunhos_do_usuario(cenario["aluno"].pk)
    assert (item["tema"], item["texto"]) == ("Mobilidade urbana", "meu texto")
    servicos.apagar_redacoes_do_aluno(cenario["aluno"].pk)
    assert not Rascunho.objects.exists()
