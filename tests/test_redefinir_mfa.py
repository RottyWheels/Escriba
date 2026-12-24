"""Redefinição do MFA de uma conta pelo administrador (ADR 0017 e 0048)."""

import pytest
from allauth.mfa.models import Authenticator
from django.contrib.sessions.models import Session
from django.urls import reverse

from escriba.contas import servicos
from escriba.contas.servicos import ErroDeRegra
from escriba.nucleo.models import EventoAuditoria, TipoEvento

from .fabricas import SENHA, ativar_mfa, criar_administrador, criar_aluno, criar_professor

pytestmark = pytest.mark.django_db


def _com_mfa_completo(usuario):
    """TOTP e códigos de recuperação, como depois de uma ativação de verdade."""
    totp = ativar_mfa(usuario)
    Authenticator.objects.create(user=usuario, type=Authenticator.Type.RECOVERY_CODES, data={})
    return totp


def _reautenticar(cliente):
    resposta = cliente.post(reverse("account_reauthenticate"), {"password": SENHA})
    assert resposta.status_code == 302


def _rota(conta):
    return reverse("contas:conta_redefinir_mfa", args=[conta.pk])


def _eventos():
    return EventoAuditoria.objects.filter(tipo=TipoEvento.MFA_DESATIVADO)


def test_apaga_o_mfa_encerra_as_sessoes_e_audita(
    client, mailoutbox, django_capture_on_commit_callbacks
):
    professor = criar_professor()
    totp = _com_mfa_completo(professor)
    client.force_login(professor)
    sessao_do_professor = client.session.session_key

    admin = criar_administrador()
    cliente = client.__class__()
    ativar_mfa(admin)
    cliente.force_login(admin)
    _reautenticar(cliente)

    # A confirmação não muda nada.
    pagina = cliente.get(_rota(professor))
    assert pagina.status_code == 200
    assert professor.email in pagina.content.decode()
    assert Authenticator.objects.filter(user=professor).count() == 2

    with django_capture_on_commit_callbacks(execute=True):
        resposta = cliente.post(_rota(professor))
    (email,) = mailoutbox
    assert email.to == [professor.email]
    assert "ativar a verificação em duas etapas de novo" in email.body
    assert resposta["Location"] == reverse("contas:conta_detalhe", args=[professor.pk])
    assert not Authenticator.objects.filter(user=professor).exists()
    assert not Session.objects.filter(session_key=sessao_do_professor).exists()
    assert Authenticator.objects.filter(user=admin).exists()

    evento = _eventos().get()
    assert (evento.ator_id, evento.alvo_id) == (admin.pk, professor.pk)
    assert evento.dados == {"autenticador_id": totp.pk}

    # No próximo login, o professor tem de ativar de novo.
    client.force_login(professor)
    resposta = client.get(reverse("contas:turma_lista"))
    assert resposta["Location"] == reverse("mfa_activate_totp")


def test_exige_reautenticacao_antes_de_apagar(entrar):
    professor = criar_professor()
    ativar_mfa(professor)
    cliente = entrar(criar_administrador())

    for resposta in (cliente.get(_rota(professor)), cliente.post(_rota(professor))):
        assert resposta.status_code == 302
        assert resposta["Location"].startswith(reverse("account_reauthenticate"))
    assert Authenticator.objects.filter(user=professor).exists()
    assert not _eventos().exists()


def test_administrador_nao_redefine_o_proprio_mfa(entrar):
    admin = criar_administrador()
    cliente = entrar(admin)
    _reautenticar(cliente)

    assert cliente.post(_rota(admin)).status_code == 403
    with pytest.raises(ErroDeRegra):
        servicos.redefinir_mfa(admin, admin)
    assert Authenticator.objects.filter(user=admin).exists()
    pagina = cliente.get(reverse("contas:conta_detalhe", args=[admin.pk])).content.decode()
    assert _rota(admin) not in pagina


def test_redefine_o_mfa_de_outro_administrador():
    admin, outro = criar_administrador(), criar_administrador()
    ativar_mfa(outro)
    servicos.redefinir_mfa(admin, outro)
    assert not Authenticator.objects.filter(user=outro).exists()


def test_so_o_administrador_redefine():
    professor, outro = criar_professor(), criar_professor()
    ativar_mfa(outro)
    with pytest.raises(ErroDeRegra):
        servicos.redefinir_mfa(professor, outro)
    assert Authenticator.objects.filter(user=outro).exists()


def test_conta_sem_mfa_nao_gera_evento(entrar):
    aluno = criar_aluno()
    cliente = entrar(criar_administrador())
    _reautenticar(cliente)

    pagina = cliente.get(reverse("contas:conta_detalhe", args=[aluno.pk])).content.decode()
    assert _rota(aluno) not in pagina
    resposta = cliente.post(_rota(aluno), follow=True)
    assert "não tem verificação em duas etapas" in resposta.content.decode()
    assert not _eventos().exists()


def test_o_cadastro_oferece_a_redefinicao_a_quem_tem_mfa(entrar):
    professor = criar_professor()
    ativar_mfa(professor)
    cliente = entrar(criar_administrador())
    pagina = cliente.get(reverse("contas:conta_detalhe", args=[professor.pk])).content.decode()
    assert _rota(professor) in pagina
