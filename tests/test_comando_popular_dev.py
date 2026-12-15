"""Comando popular_dev: dados de exemplo do ambiente de desenvolvimento."""

from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from escriba.atividades.models import Atividade, TextoMotivador
from escriba.redacoes.models import Redacao

from .fabricas import criar_professor, criar_turma

pytestmark = pytest.mark.django_db


def _popular(professor, **opcoes):
    saida = StringIO()
    call_command("popular_dev", professor=professor.email, stdout=saida, **opcoes)
    return saida.getvalue()


def test_popula_a_turma_e_pode_rodar_de_novo(settings):
    settings.DEBUG = True
    turma = criar_turma()
    _popular(turma.professor)
    _popular(turma.professor)
    assert turma.alunos.filter(turma_aprovada_em__isnull=False).count() == 6
    assert Atividade.objects.get().situacao() == "aberta"
    assert TextoMotivador.objects.count() == 3
    assert Redacao.objects.filter(turma=turma).count() == 6


def test_so_roda_com_debug(settings):
    settings.DEBUG = False
    turma = criar_turma()
    with pytest.raises(CommandError, match="desenvolvimento"):
        _popular(turma.professor)
    assert not turma.alunos.exists()


def test_pede_o_nome_quando_ha_mais_de_uma_turma(settings):
    settings.DEBUG = True
    professor = criar_professor()
    criar_turma(professor)
    criar_turma(professor)
    with pytest.raises(CommandError, match="--turma"):
        _popular(professor)
