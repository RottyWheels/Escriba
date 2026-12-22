"""Tela da trilha de auditoria para o administrador (ADR 0048)."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from escriba.contas import servicos, trilha
from escriba.nucleo.models import EventoAuditoria, TipoEvento
from escriba.nucleo.servicos import registrar_evento

from .fabricas import (
    criar_administrador,
    criar_aluno,
    criar_campus,
    criar_professor,
    criar_turma,
)

pytestmark = pytest.mark.django_db


def _linhas(admin, **filtros):
    return trilha.apresentar(admin, trilha.filtrar(admin, **filtros))


def test_resolve_nomes_de_conta_campus_e_turma():
    admin = criar_administrador(nome="Ana Admin")
    turma = criar_turma()
    aluno = criar_aluno(turma, nome="Bruno Aluno")
    registrar_evento(
        TipoEvento.ALUNO_TURMA_APROVADA, ator=admin, alvo=aluno, dados={"turma_id": turma.pk}
    )
    registrar_evento(TipoEvento.CAMPUS_RENOMEADO, ator=admin, alvo=turma.campus)
    campus, entrada = _linhas(admin)
    assert entrada["ator"] == f"Ana Admin ({admin.email})"
    assert entrada["alvo"] == f"Bruno Aluno ({aluno.email})"
    assert entrada["detalhes"] == [f"Turma: {turma.nome} (#{turma.pk})"]
    assert campus["alvo"] == f"Campus: {turma.campus.nome} (#{turma.campus.pk})"


def test_conta_excluida_e_objetos_que_nao_existem_mais():
    admin = criar_administrador()
    aluno = criar_aluno()
    professor = criar_professor()
    pk_aluno, pk_professor = aluno.pk, professor.pk
    servicos.excluir_conta(aluno)
    servicos.excluir_conta(professor)
    campus = criar_campus()
    pk_campus = campus.pk
    servicos.excluir_campus(admin, campus)

    linhas = _linhas(admin, tipo=TipoEvento.CONTA_EXCLUIDA)
    assert [linha["alvo"] for linha in linhas] == [
        f"Conta excluída (#{pk_professor})",
        f"Conta excluída (#{pk_aluno})",
    ]
    (excluido,) = _linhas(admin, tipo=TipoEvento.CAMPUS_EXCLUIDO)
    assert excluido["alvo"] == f"Campus #{pk_campus} (não existe mais)"
    assert len(_linhas(admin, ator=f"#{pk_aluno}")) == 1


def test_filtros_por_ator_alvo_e_periodo():
    admin = criar_administrador(nome="Ana Admin")
    professor = criar_professor(aprovado=False, nome="Paulo Professor", matricula="123456")
    servicos.aprovar_professor(admin, professor)
    campus = servicos.criar_campus(admin, "Campus Irecê")

    assert len(_linhas(admin, ator="ana adm")) == 2
    assert _linhas(admin, ator="ninguém") == []
    for termo in ("paulo", professor.email, "123456", f"#{professor.pk}"):
        (aprovado,) = _linhas(admin, alvo=termo, tipo=TipoEvento.PROFESSOR_APROVADO)
        assert aprovado["alvo"] == f"Paulo Professor ({professor.email})"
    (criado,) = _linhas(admin, alvo="irec", alvo_tipo=trilha.CAMPUS)
    assert criado["evento"] == TipoEvento.CAMPUS_CRIADO.label
    assert len(_linhas(admin, alvo=f"#{campus.pk}", alvo_tipo=trilha.CAMPUS)) == 1
    assert _linhas(admin, alvo="paulo", alvo_tipo="redacoes.redacao") == []

    hoje = timezone.localdate()
    assert len(_linhas(admin, de=hoje, ate=hoje)) == 2
    assert _linhas(admin, de=hoje + timedelta(days=1)) == []
    assert _linhas(admin, ate=hoje - timedelta(days=1)) == []


def _consultas():
    return EventoAuditoria.objects.filter(tipo=TipoEvento.AUDITORIA_CONSULTADA)


def test_tela_registra_a_abertura_e_nao_os_filtros_nem_as_paginas(entrar):
    admin = criar_administrador()
    cliente = entrar(admin)
    url = reverse("contas:auditoria")
    assert cliente.get(url).status_code == 200
    (evento,) = _consultas()
    assert (evento.ator_id, evento.alvo_id, evento.dados) == (admin.pk, None, {})

    for parametros in ({"tipo": TipoEvento.LOGIN}, {"page": "1"}, {"limpar": "1"}):
        assert cliente.get(url, parametros).status_code == 200
    assert _consultas().count() == 1

    cliente.get(url)  # abrir a tela de novo, pelo menu
    assert _consultas().count() == 2


def test_link_direto_para_um_filtro_registra_a_primeira_abertura_da_sessao(entrar):
    cliente = entrar(criar_administrador())
    url = reverse("contas:auditoria")
    cliente.get(url, {"tipo": TipoEvento.LOGIN})
    cliente.get(url, {"tipo": TipoEvento.LOGIN, "page": "1"})
    assert _consultas().count() == 1


def test_data_invalida_nao_mostra_eventos(entrar):
    admin = criar_administrador()
    registrar_evento(TipoEvento.LOGIN, ator=admin, alvo=admin)
    resposta = entrar(admin).get(reverse("contas:auditoria"), {"de": "2026-02-30"})
    assert resposta.status_code == 200
    assert resposta.context["linhas"] == []


def test_paginas_mantem_os_filtros(entrar):
    admin = criar_administrador()
    for _ in range(51):
        registrar_evento(TipoEvento.LOGIN, ator=admin, alvo=admin)
    cliente = entrar(admin)
    resposta = cliente.get(reverse("contas:auditoria"), {"tipo": TipoEvento.LOGIN})
    assert "?tipo=login&page=2" in resposta.content.decode()
