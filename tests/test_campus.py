"""Gestão de campus pelo administrador (ADR 0048)."""

import pytest
from django.urls import reverse

from escriba.contas import servicos
from escriba.contas.models import Campus
from escriba.contas.servicos import ErroDeRegra
from escriba.nucleo.models import EventoAuditoria, TipoEvento

from .fabricas import criar_administrador, criar_campus, criar_professor, criar_turma

pytestmark = pytest.mark.django_db


def _eventos(tipo):
    return list(EventoAuditoria.objects.filter(tipo=tipo))


def test_admin_cria_campus_e_grava_auditoria():
    admin = criar_administrador()
    campus = servicos.criar_campus(admin, "  Campus   Salvador ")
    assert campus.nome == "Campus Salvador"
    (evento,) = _eventos(TipoEvento.CAMPUS_CRIADO)
    assert (evento.ator_id, evento.alvo_tipo, evento.alvo_id) == (
        admin.pk,
        "contas.campus",
        campus.pk,
    )


def test_nome_repetido_ou_vazio_e_recusado_sem_diferenciar_maiusculas():
    admin = criar_administrador()
    criar_campus("Campus Salvador")
    with pytest.raises(ErroDeRegra) as repetido:
        servicos.criar_campus(admin, "campus SALVADOR")
    assert repetido.value.codigo == "campus_repetido"
    with pytest.raises(ErroDeRegra) as vazio:
        servicos.criar_campus(admin, "   ")
    assert vazio.value.codigo == "campus_sem_nome"
    assert not _eventos(TipoEvento.CAMPUS_CRIADO)


def test_so_o_administrador_gerencia_campus():
    professor = criar_professor()
    campus = criar_campus()
    for acao in (
        lambda: servicos.criar_campus(professor, "Novo"),
        lambda: servicos.renomear_campus(professor, campus, "Outro"),
        lambda: servicos.excluir_campus(professor, campus),
    ):
        with pytest.raises(ErroDeRegra) as erro:
            acao()
        assert erro.value.codigo == "sem_permissao"


def test_renomear_grava_evento_so_quando_o_nome_muda():
    admin = criar_administrador()
    campus = criar_campus("Antigo")
    servicos.renomear_campus(admin, campus, "Antigo")
    assert not _eventos(TipoEvento.CAMPUS_RENOMEADO)
    servicos.renomear_campus(admin, campus, "Novo")
    campus.refresh_from_db()
    assert campus.nome == "Novo"
    assert len(_eventos(TipoEvento.CAMPUS_RENOMEADO)) == 1


def test_exclui_campus_vazio_mas_nao_com_turma_arquivada():
    admin = criar_administrador()
    vazio = criar_campus()
    servicos.excluir_campus(admin, vazio)
    assert not Campus.objects.filter(pk=vazio.pk).exists()
    (evento,) = _eventos(TipoEvento.CAMPUS_EXCLUIDO)
    assert evento.alvo_id == vazio.pk
    ocupado = criar_turma(arquivada=True).campus
    with pytest.raises(ErroDeRegra) as erro:
        servicos.excluir_campus(admin, ocupado)
    assert erro.value.codigo == "campus_com_turmas"
    assert Campus.objects.filter(pk=ocupado.pk).exists()


def test_telas_de_campus(entrar):
    admin = criar_administrador()
    ocupado = criar_turma().campus
    cliente = entrar(admin)
    lista = cliente.get(reverse("contas:campus_lista")).content.decode()
    assert ocupado.nome in lista
    assert reverse("contas:campus_excluir", args=[ocupado.pk]) not in lista

    resposta = cliente.post(reverse("contas:campus_criar"), {"nome": "Campus Novo"})
    assert resposta["Location"] == reverse("contas:campus_lista")
    novo = Campus.objects.get(nome="Campus Novo")

    # nome repetido volta ao formulário com o erro no campo
    repetido = cliente.post(reverse("contas:campus_criar"), {"nome": "campus novo"})
    assert repetido.status_code == 200
    assert "Já existe um campus com este nome." in repetido.content.decode()

    cliente.post(reverse("contas:campus_editar", args=[novo.pk]), {"nome": "Campus Renomeado"})
    novo.refresh_from_db()
    assert novo.nome == "Campus Renomeado"

    # a mesma gravação sobre o próprio nome não é "repetido"
    mesmo = cliente.post(reverse("contas:campus_editar", args=[novo.pk]), {"nome": novo.nome})
    assert mesmo.status_code == 302

    cliente.post(reverse("contas:campus_excluir", args=[novo.pk]))
    assert not Campus.objects.filter(pk=novo.pk).exists()


def test_excluir_campus_com_turma_pela_tela_mostra_erro(entrar):
    ocupado = criar_turma().campus
    cliente = entrar(criar_administrador())
    resposta = cliente.post(reverse("contas:campus_excluir", args=[ocupado.pk]), follow=True)
    assert "tem turmas" in resposta.content.decode()
    assert Campus.objects.filter(pk=ocupado.pk).exists()
