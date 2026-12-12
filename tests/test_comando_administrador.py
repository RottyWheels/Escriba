"""Comando criar_administrador: o sistema começa vazio (ADR 0017)."""

from io import StringIO

import pytest
from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command

from redawrite.nucleo.models import EventoAuditoria

from .fabricas import SENHA, criar_aluno

pytestmark = pytest.mark.django_db
Usuario = get_user_model()
COMANDO = "redawrite.contas.management.commands.criar_administrador"


def _criar(**opcoes):
    saida = StringIO()
    call_command(
        "criar_administrador", email="Adm@Escola.edu.br", nome="Adm", stdout=saida, **opcoes
    )
    return saida.getvalue()


def test_cria_administrador_sem_perguntar(monkeypatch):
    monkeypatch.setenv("REDAWRITE_SENHA_ADMIN", SENHA)
    saida = _criar(interativo=False)
    admin = Usuario.objects.get()
    assert admin.email == "adm@escola.edu.br"
    assert admin.perfil == "administrador"
    assert admin.is_staff
    assert admin.check_password(SENHA)
    assert EmailAddress.objects.get(user=admin).verified
    evento = EventoAuditoria.objects.get()
    assert (evento.tipo, evento.alvo_id, evento.ator_id) == ("administrador_criado", admin.pk, None)
    assert "MFA" in saida


def test_cria_administrador_perguntando_a_senha(monkeypatch):
    respostas = iter([SENHA, SENHA])
    monkeypatch.setattr(f"{COMANDO}.getpass", lambda prompt: next(respostas))
    _criar()
    assert Usuario.objects.get().perfil == "administrador"


def test_senhas_diferentes(monkeypatch):
    respostas = iter([SENHA, "outra senha qualquer"])
    monkeypatch.setattr(f"{COMANDO}.getpass", lambda prompt: next(respostas))
    with pytest.raises(CommandError, match="não conferem"):
        _criar()
    assert not Usuario.objects.exists()


def test_senha_fraca_ou_vazia(monkeypatch):
    monkeypatch.setenv("REDAWRITE_SENHA_ADMIN", "123")
    with pytest.raises(CommandError):
        _criar(interativo=False)
    monkeypatch.delenv("REDAWRITE_SENHA_ADMIN")
    with pytest.raises(CommandError, match="vazia"):
        _criar(interativo=False)
    assert not Usuario.objects.exists()


def test_email_repetido(monkeypatch):
    criar_aluno(email="adm@escola.edu.br")
    monkeypatch.setenv("REDAWRITE_SENHA_ADMIN", SENHA)
    with pytest.raises(CommandError, match="Já existe"):
        _criar(interativo=False)
