"""Comando popular_dev: dados de exemplo do ambiente de desenvolvimento."""

from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django.utils import timezone

from escriba.atividades.models import Atividade, TextoMotivador
from escriba.correcao.models import Correcao, Marcador
from escriba.denuncias.management.commands.popular_dev import SENHA_DE_TESTE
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
    assert turma.vinculos.aprovados().count() == 6
    assert sorted(a.situacao() for a in Atividade.objects.all()) == ["aberta", "encerrada"]
    assert TextoMotivador.objects.count() == 5
    assert Redacao.objects.filter(turma=turma).count() == 12


def test_cria_correcoes_publicadas_em_rascunho_e_redacoes_por_corrigir(settings):
    settings.DEBUG = True
    turma = criar_turma()
    _popular(turma.professor)
    _popular(turma.professor)

    encerradas = Redacao.objects.filter(turma=turma, atividade__prazo_em__lt=timezone.now())
    status = sorted(encerradas.values_list("status", flat=True))
    assert status == sorted(["concluida"] * 3 + ["em_correcao"] + ["aguardando"] * 2)

    publicadas = Correcao.objects.filter(concluida_em__isnull=False)
    assert sorted(c.nota_final for c in publicadas) == [400, 880, 960]
    assert all(c.comentario and c.marcadores.exists() for c in publicadas)
    rascunho = Correcao.objects.get(concluida_em__isnull=True)
    assert rascunho.notas() == [160, 120, None, None, None]
    # A repetição marca todas as ocorrências da palavra, num grupo só.
    repeticao = Marcador.objects.filter(tipo__codigo="repeticao")
    assert repeticao.count() == 2
    assert repeticao.values("grupo").distinct().count() == 1


def test_so_roda_com_debug(settings):
    settings.DEBUG = False
    turma = criar_turma()
    with pytest.raises(CommandError, match="desenvolvimento"):
        _popular(turma.professor)
    assert not turma.vinculos.exists()


def test_pede_o_nome_quando_ha_mais_de_uma_turma(settings):
    settings.DEBUG = True
    professor = criar_professor()
    criar_turma(professor)
    criar_turma(professor)
    with pytest.raises(CommandError, match="--turma"):
        _popular(professor)


def test_ambiente_de_teste_online_aprova_professor_e_cria_a_turma(settings):
    settings.DEBUG = False
    professor = criar_professor(aprovado=False)
    _popular(
        professor,
        permitir_sem_debug=True,
        aprovar_professor=True,
        criar_turma=True,
        turma="Turma de teste",
        senha="outra-senha-de-teste-9",
    )
    professor.refresh_from_db()
    turma = professor.turmas_lecionadas.get()
    assert professor.professor_aprovado_em is not None
    assert turma.nome == "Turma de teste"
    assert turma.vinculos.aprovados().count() == 6
    assert turma.vinculos.first().aluno.check_password("outra-senha-de-teste-9")


def test_fora_do_debug_a_senha_precisa_ser_propria(settings):
    settings.DEBUG = False
    turma = criar_turma()
    for senha in (None, SENHA_DE_TESTE, "curta"):
        with pytest.raises(CommandError):
            _popular(turma.professor, permitir_sem_debug=True, senha=senha)
    assert not turma.vinculos.exists()


def test_senha_informada_troca_a_das_contas_de_exemplo_que_ja_existem(settings):
    settings.DEBUG = True
    turma = criar_turma()
    _popular(turma.professor)
    settings.DEBUG = False

    saida = _popular(turma.professor, permitir_sem_debug=True, senha="uma-senha-nova-e-longa-7")

    assert all(v.aluno.check_password("uma-senha-nova-e-longa-7") for v in turma.vinculos.all())
    assert "uma-senha-nova-e-longa-7" not in saida
