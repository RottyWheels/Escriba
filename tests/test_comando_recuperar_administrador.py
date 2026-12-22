"""`recuperar_administrador`: MFA do único administrador pelo servidor (ADR 0048)."""

import pytest
from allauth.mfa.models import Authenticator
from django.contrib.sessions.models import Session
from django.core.management import CommandError, call_command

from escriba.nucleo.models import EventoAuditoria, TipoEvento

from .fabricas import ativar_mfa, criar_administrador, criar_professor

pytestmark = pytest.mark.django_db


def _com_mfa(usuario):
    ativar_mfa(usuario)
    Authenticator.objects.create(user=usuario, type=Authenticator.Type.RECOVERY_CODES, data={})
    return usuario


def test_apaga_o_mfa_encerra_as_sessoes_audita_e_avisa(
    client, mailoutbox, django_capture_on_commit_callbacks
):
    admin = _com_mfa(criar_administrador())
    client.force_login(admin)

    with django_capture_on_commit_callbacks(execute=True):
        call_command("recuperar_administrador", email=admin.email.upper(), interativo=False)

    assert not Authenticator.objects.filter(user=admin).exists()
    assert not Session.objects.exists()
    evento = EventoAuditoria.objects.get(tipo=TipoEvento.MFA_DESATIVADO)
    assert (evento.ator_id, evento.alvo_id) == (None, admin.pk)
    assert [email.to for email in mailoutbox] == [[admin.email]]


@pytest.mark.parametrize("digitado", ["", "outra@escola.edu.br"])
def test_sem_confirmar_o_email_nada_muda(monkeypatch, digitado):
    admin = _com_mfa(criar_administrador())
    monkeypatch.setattr("builtins.input", lambda _pergunta: digitado)
    with pytest.raises(CommandError):
        call_command("recuperar_administrador", email=admin.email)
    assert Authenticator.objects.filter(user=admin).count() == 2


def test_confirmacao_no_terminal(monkeypatch):
    admin = _com_mfa(criar_administrador())
    monkeypatch.setattr("builtins.input", lambda _pergunta: admin.email)
    call_command("recuperar_administrador", email=admin.email)
    assert not Authenticator.objects.filter(user=admin).exists()


def test_so_vale_para_administrador_com_mfa():
    professor = _com_mfa(criar_professor())
    sem_mfa = criar_administrador()
    for email in (professor.email, sem_mfa.email, "ninguem@escola.edu.br"):
        with pytest.raises(CommandError):
            call_command("recuperar_administrador", email=email, interativo=False)
    assert Authenticator.objects.filter(user=professor).count() == 2
