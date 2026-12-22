"""Email marcado como verificado pelo administrador (ADR 0048)."""

import pytest
from allauth.account.models import EmailAddress
from django.urls import reverse

from escriba.contas import servicos
from escriba.contas.servicos import ErroDeRegra
from escriba.nucleo.models import EventoAuditoria, TipoEvento

from .fabricas import SENHA, ativar_mfa, criar_administrador, criar_aluno, criar_professor

pytestmark = pytest.mark.django_db


def _sem_verificar():
    conta = criar_aluno()
    EmailAddress.objects.filter(user=conta).update(verified=False)
    return conta


def _rota(conta):
    return reverse("contas:conta_verificar_email", args=[conta.pk])


def _ficha(cliente, conta):
    return cliente.get(reverse("contas:conta_detalhe", args=[conta.pk])).content.decode()


def _eventos():
    return EventoAuditoria.objects.filter(tipo=TipoEvento.EMAIL_VERIFICADO)


def test_marca_como_verificado_depois_de_reautenticar(client):
    conta, admin = _sem_verificar(), criar_administrador()
    ativar_mfa(admin)
    client.force_login(admin)
    assert _rota(conta) in _ficha(client, conta)

    # Sem reautenticar, nada muda.
    resposta = client.post(_rota(conta))
    assert reverse("account_reauthenticate") in resposta["Location"]
    assert not servicos.email_verificado(conta)

    client.post(reverse("account_reauthenticate"), {"password": SENHA})
    assert conta.email in client.get(_rota(conta)).content.decode()
    assert not servicos.email_verificado(conta)

    client.post(_rota(conta))
    assert servicos.email_verificado(conta)
    assert EmailAddress.objects.get(user=conta).primary
    evento = _eventos().get()
    assert (evento.ator_id, evento.alvo_id) == (admin.pk, conta.pk)
    assert _rota(conta) not in _ficha(client, conta)


def test_cria_o_endereco_que_falta():
    conta = criar_aluno()
    EmailAddress.objects.filter(user=conta).delete()
    servicos.verificar_email(criar_administrador(), conta)
    assert servicos.email_verificado(conta)


def test_recusa_email_ja_verificado_e_quem_nao_e_administrador():
    conta, admin = _sem_verificar(), criar_administrador()
    with pytest.raises(ErroDeRegra):
        servicos.verificar_email(criar_professor(), conta)
    with pytest.raises(ErroDeRegra):
        servicos.verificar_email(admin, admin)
    servicos.verificar_email(admin, conta)
    with pytest.raises(ErroDeRegra):
        servicos.verificar_email(admin, conta)
    assert _eventos().count() == 1


def test_recusa_email_verificado_em_outra_conta():
    conta, outra = _sem_verificar(), criar_aluno()
    EmailAddress.objects.create(user=outra, email=conta.email, verified=True)
    with pytest.raises(ErroDeRegra):
        servicos.verificar_email(criar_administrador(), conta)
    assert not servicos.email_verificado(conta)
