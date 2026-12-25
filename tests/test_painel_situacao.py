"""Painel de situação do administrador (ADR 0048)."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from escriba.contas import servicos
from escriba.denuncias import servicos as denuncias
from escriba.denuncias.models import Denuncia
from escriba.nucleo.models import ExecucaoDeExpurgo, Expurgo
from escriba.nucleo.servicos import ultimos_expurgos

from .fabricas import ativar_mfa, criar_administrador, criar_aluno, criar_professor

pytestmark = pytest.mark.django_db

COMANDOS = {
    Expurgo.AUDITORIA: "expurgar_auditoria",
    Expurgo.DENUNCIAS: "excluir_denuncias_vencidas",
    Expurgo.AVISOS: "expurgar_avisos",
    Expurgo.RASCUNHOS: "expurgar_rascunhos",
    Expurgo.CONTAS: "expurgar_contas_nao_confirmadas",
}


def _denuncia(dias: int, *, respondida: bool = False):
    denuncia = denuncias.registrar(criar_aluno(), tipo="outro", texto="Um relato")
    campos = {"criado_em": timezone.now() - timedelta(days=dias)}
    if respondida:
        campos |= {"status": "respondida", "resposta": "ok", "respondida_em": timezone.now()}
    Denuncia.objects.filter(pk=denuncia.pk).update(**campos)


def test_conta_so_as_denuncias_sem_resposta_vencidas_ou_perto_do_prazo():
    for dias in (1, 9, 11, 14, 16):
        _denuncia(dias)
    _denuncia(30, respondida=True)
    assert denuncias.indicadores_do_prazo() == {"abertas": 5, "vencidas": 1, "perto_do_prazo": 2}


def test_conta_quem_esta_sem_mfa_ignorando_alunos_e_contas_desativadas():
    ativar_mfa(criar_administrador())
    criar_administrador()
    ativar_mfa(criar_professor())
    criar_professor()
    criar_professor(aprovado=False)
    criar_professor(is_active=False)
    criar_aluno()
    assert servicos.contas_sem_mfa() == {"professores": 2, "administradores": 1}


@pytest.mark.parametrize(("expurgo", "comando"), COMANDOS.items())
def test_cada_comando_registra_a_execucao_mesmo_sem_apagar_nada(expurgo, comando):
    call_command(comando, "--dry-run")
    assert not ExecucaoDeExpurgo.objects.exists()

    call_command(comando)
    call_command(comando)

    execucao = ExecucaoDeExpurgo.objects.get()
    assert execucao.expurgo == expurgo
    assert timezone.now() - execucao.executado_em < timedelta(minutes=1)


def test_expurgo_que_nunca_rodou_aparece_sem_data():
    assert [linha["executado_em"] for linha in ultimos_expurgos()] == [None] * len(Expurgo)


def test_tela_mostra_os_contadores_sem_nomes_nem_emails(entrar):
    admin = criar_administrador()
    professor = criar_professor(aprovado=False, nome="Fulana Pendente")
    _denuncia(16)
    call_command("expurgar_avisos")

    resposta = entrar(admin).get(reverse("contas:situacao"))

    assert resposta.context["professores_pendentes"] == 1
    assert resposta.context["denuncias"] == {"abertas": 1, "vencidas": 1, "perto_do_prazo": 0}
    assert resposta.context["sem_mfa"] == {"professores": 1, "administradores": 0}
    html = resposta.content.decode()
    assert "Nunca registrado" in html
    assert professor.nome not in html
    assert professor.email not in html


def test_painel_do_administrador_leva_a_situacao(entrar):
    resposta = entrar(criar_administrador()).get(reverse("contas:painel"))
    assert reverse("contas:situacao") in resposta.content.decode()
