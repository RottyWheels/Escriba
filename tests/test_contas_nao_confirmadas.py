"""Contas sem email confirmado são apagadas depois de 3 dias (ADR 0068)."""

from datetime import timedelta

import pytest
from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from escriba.contas import servicos
from escriba.contas.models import Bloqueio
from escriba.nucleo.models import EventoAuditoria, ExecucaoDeExpurgo, Expurgo

from .fabricas import SENHA, criar_turma

pytestmark = pytest.mark.django_db
Usuario = get_user_model()


def _conta(email="ana@escola.edu.br", *, dias=4, confirmado=False, perfil="aluno", **campos):
    usuario = Usuario.objects.create_user(email, SENHA, nome="Ana", perfil=perfil, **campos)
    EmailAddress.objects.create(user=usuario, email=email, verified=confirmado, primary=True)
    Usuario.objects.filter(pk=usuario.pk).update(criado_em=timezone.now() - timedelta(days=dias))
    return usuario


def _existe(usuario) -> bool:
    return Usuario.objects.filter(pk=usuario.pk).exists()


@pytest.mark.parametrize("perfil", ["aluno", "professor"])
def test_apaga_a_conta_vencida_e_registra(perfil):
    usuario = _conta(perfil=perfil)
    call_command("expurgar_contas_nao_confirmadas")
    assert not _existe(usuario)
    assert not EmailAddress.objects.exists()
    evento = EventoAuditoria.objects.get()
    assert (evento.tipo, evento.ator_id, evento.alvo_id) == ("conta_excluida", None, usuario.pk)
    assert ExecucaoDeExpurgo.objects.get().expurgo == Expurgo.CONTAS


def test_simulacao_nao_apaga():
    usuario = _conta()
    assert servicos.expurgar_contas_nao_confirmadas(simular=True) == 1
    assert _existe(usuario)
    assert not ExecucaoDeExpurgo.objects.exists()


def test_o_que_fica():
    nova = _conta("nova@escola.edu.br", dias=2)
    confirmada = _conta("confirmada@escola.edu.br", confirmado=True)
    ja_entrou = _conta("entrou@escola.edu.br")
    Usuario.objects.filter(pk=ja_entrou.pk).update(last_login=timezone.now())
    trocou_de_email = _conta("antigo@escola.edu.br", confirmado=True)
    EmailAddress.objects.create(user=trocou_de_email, email="novo@escola.edu.br", verified=False)
    excluida = _conta(f"anonimo-1-abc@{servicos.DOMINIO_ANONIMO}", perfil="professor")
    bloqueada = _conta("bloqueada@escola.edu.br")
    Bloqueio.objects.create(usuario=bloqueada, referencia=1, inicio=timezone.now())
    com_turma = _conta("prof@escola.edu.br", perfil="professor")
    criar_turma(com_turma)
    administrador = _conta("adm@escola.edu.br", perfil="administrador")

    assert servicos.expurgar_contas_nao_confirmadas() == 0
    ficam = [nova, confirmada, ja_entrou, trocou_de_email, excluida, bloqueada, com_turma]
    assert all(_existe(conta) for conta in [*ficam, administrador])


def _cadastro(**mudancas):
    return {
        "nome": "Ana de Verdade",
        "email": "ana@escola.edu.br",
        "perfil": "aluno",
        "matricula": "2026INF01",
        "password1": SENHA,
        "password2": SENHA,
        "declara_idade": "on",
        "aceita_termos": "on",
        **mudancas,
    }


@pytest.mark.parametrize(
    "antiga",
    [
        {"email": "ana@escola.edu.br"},
        {"email": "intruso@escola.edu.br", "matricula": "2026INF01"},
    ],
    ids=["email", "matricula"],
)
def test_cadastro_retoma_o_que_uma_conta_vencida_prendia(client, antiga):
    """Sem esperar o comando agendado."""
    presa = _conta(**antiga)
    client.post(reverse("account_signup"), _cadastro())
    assert not _existe(presa)
    assert Usuario.objects.get().nome == "Ana de Verdade"


def test_email_de_confirmacao_avisa_o_prazo(client):
    from django.core import mail

    client.post(reverse("account_signup"), _cadastro())
    (email,) = mail.outbox
    assert "3 dias" in email.body
    assert "3 dias" in email.alternatives[0][0]
