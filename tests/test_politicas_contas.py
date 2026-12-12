"""Funções de política de contas: puras, testadas sem banco (ADR 0011 e 0017)."""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.utils import timezone

from redawrite.contas import politicas
from redawrite.contas.models import Perfil, Turma, Usuario

AGORA = timezone.now()


def _usuario(perfil=Perfil.ALUNO, pk=1, **campos):
    return Usuario(pk=pk, perfil=perfil, **campos)


def _professor(pk=10, aprovado=True, **campos):
    return _usuario(
        Perfil.PROFESSOR, pk, professor_aprovado_em=AGORA if aprovado else None, **campos
    )


def _turma(pk=100, professor_id=10, arquivada=False):
    return Turma(pk=pk, professor_id=professor_id, arquivada_em=AGORA if arquivada else None)


ANONIMO = AnonymousUser()


def test_perfis():
    assert politicas.e_aluno(_usuario())
    assert politicas.e_administrador(_usuario(Perfil.ADMINISTRADOR))
    assert politicas.e_professor_aprovado(_professor())
    assert not politicas.e_professor_aprovado(_professor(aprovado=False))
    assert not politicas.e_aluno(_usuario(is_active=False))
    for funcao in (politicas.e_aluno, politicas.e_administrador, politicas.e_professor_aprovado):
        assert not funcao(ANONIMO)


def test_gerenciar_e_alterar_turma():
    dono, outro = _professor(10), _professor(11)
    assert politicas.pode_gerenciar_turmas(dono)
    assert not politicas.pode_gerenciar_turmas(_professor(aprovado=False))
    assert not politicas.pode_gerenciar_turmas(_usuario(Perfil.ADMINISTRADOR))
    assert politicas.pode_alterar_turma(dono, _turma())
    assert not politicas.pode_alterar_turma(dono, _turma(arquivada=True))
    assert not politicas.pode_alterar_turma(outro, _turma())


def test_decidir_entrada():
    dono = _professor(10)
    turma = _turma(100)
    aluno = _usuario(pk=2, turma_id=100)
    assert politicas.pode_decidir_entrada(dono, turma, aluno)
    assert not politicas.pode_decidir_entrada(_professor(11), turma, aluno)
    assert not politicas.pode_decidir_entrada(dono, turma, _usuario(pk=3, turma_id=101))
    assert not politicas.pode_decidir_entrada(dono, turma, _professor(12))


@pytest.mark.parametrize(
    ("turma_id", "turma_atual", "esperado"),
    [
        (None, None, True),  # sem turma: pede
        (100, _turma(100), False),  # turma ativa: só o admin troca
        (100, _turma(100, arquivada=True), True),  # turma arquivada: escolhe outra
        (100, None, False),  # estado incoerente: nega
    ],
)
def test_pedir_turma(turma_id, turma_atual, esperado):
    assert politicas.pode_pedir_turma(_usuario(turma_id=turma_id), turma_atual) is esperado


def test_so_aluno_pede_turma():
    assert not politicas.pode_pedir_turma(_professor(), None)
    assert not politicas.pode_pedir_turma(ANONIMO, None)


def test_turma_arquivada_nao_recebe_pedidos():
    assert politicas.pode_entrar_na_turma(_turma())
    assert not politicas.pode_entrar_na_turma(_turma(arquivada=True))


def test_decidir_professor():
    admin = _usuario(Perfil.ADMINISTRADOR, 1)
    pendente = _professor(10, aprovado=False)
    assert politicas.pode_decidir_professor(admin, pendente)
    assert not politicas.pode_decidir_professor(admin, _professor(11))
    assert not politicas.pode_decidir_professor(
        admin, _professor(12, aprovado=False, is_active=False)
    )
    assert not politicas.pode_decidir_professor(admin, _usuario(pk=3))
    assert not politicas.pode_decidir_professor(_professor(), pendente)


def test_alterar_turma_de_aluno():
    admin = _usuario(Perfil.ADMINISTRADOR, 1)
    assert politicas.pode_alterar_turma_de_aluno(admin, _usuario(pk=2))
    assert not politicas.pode_alterar_turma_de_aluno(admin, _professor())
    assert not politicas.pode_alterar_turma_de_aluno(_professor(), _usuario(pk=2))


def test_excluir_a_propria_conta():
    assert politicas.pode_excluir_a_propria_conta(_usuario())
    assert politicas.pode_excluir_a_propria_conta(_professor(aprovado=False))
    assert not politicas.pode_excluir_a_propria_conta(_usuario(Perfil.ADMINISTRADOR))
    assert not politicas.pode_excluir_a_propria_conta(ANONIMO)
