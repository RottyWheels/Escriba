"""Correção: restrições do banco, nota final gerada, tipos semeados (ADR 0018) e
escopo `visiveis_para` (ADR 0017)."""

import uuid

import pytest
from django.contrib.auth.models import AnonymousUser
from django.db import IntegrityError, transaction
from django.utils import timezone

from escriba.correcao.models import Correcao, Marcador, MarcadorTipo

from .fabricas import (
    criar_administrador,
    criar_correcao,
    criar_professor,
    criar_redacao,
    tipo,
)

pytestmark = pytest.mark.django_db
TEXTO = {"inicio": 0, "fim": 5}
AREA = {"pagina": 1, "x": 0.1, "y": 0.2, "largura": 0.3, "altura": 0.1}
NOTAS = {f"nota_c{i}": 120 for i in range(1, 6)}


def _recusa(funcao, **campos):
    with pytest.raises(IntegrityError), transaction.atomic():
        funcao(**campos)


def _marcador(**campos):
    campos.setdefault("correcao", criar_correcao())
    campos.setdefault("tipo", tipo())
    return Marcador.objects.create(**campos)


# ---------------------------------------------------------------- tipos
def test_tipos_semeados_com_estilo_unico():
    """RF21 a RF24 e RNF12: cada tipo tem estilo próprio, não só cor."""
    tipos = list(MarcadorTipo.objects.values_list("codigo", "estilo"))
    assert [codigo for codigo, _ in tipos] == [
        "ortografia",
        "gramatica",
        "repeticao",
        "estrutura",
        "argumentacao",
    ]
    assert len({estilo for _, estilo in tipos}) == len(tipos)


def test_estilo_repetido_e_recusado():
    _recusa(
        MarcadorTipo.objects.create,
        codigo="coesao",
        nome="Coesão",
        sigla="COE",
        cor="#000000",
        estilo="ondulado",
        ordem=99,
    )


def test_cor_em_hexadecimal():
    _recusa(
        MarcadorTipo.objects.create,
        codigo="coesao",
        nome="Coesão",
        sigla="COE",
        cor="#GGGGGG",
        estilo="caixa",
        ordem=99,
    )


# --------------------------------------------------------------- correção
def test_uma_correcao_por_redacao():
    """RN11."""
    correcao = criar_correcao()
    _recusa(criar_correcao, redacao=correcao.redacao)


@pytest.mark.parametrize("valor", [0, 40, 80, 120, 160, 200])
def test_notas_validas(valor):
    criar_correcao(nota_c1=valor)


@pytest.mark.parametrize("valor", [1, 100, 220])
def test_notas_invalidas(valor):
    _recusa(criar_correcao, nota_c3=valor)


def test_nota_final_e_gerada_pelo_banco():
    correcao = criar_correcao(**NOTAS)
    correcao.refresh_from_db()
    assert correcao.nota_final == 600
    Correcao.objects.filter(pk=correcao.pk).update(nota_c5=200)
    correcao.refresh_from_db()
    assert correcao.nota_final == 680


def test_nota_final_nula_enquanto_falta_competencia():
    correcao = criar_correcao(**{**NOTAS, "nota_c2": None})
    correcao.refresh_from_db()
    assert correcao.nota_final is None


def test_concluida_exige_as_cinco_notas():
    _recusa(criar_correcao, concluida_em=timezone.now(), nota_c1=200)
    criar_correcao(concluida_em=timezone.now(), **NOTAS)


def test_comentario_geral_tem_limite():
    _recusa(criar_correcao, comentario="a" * 5001)


def test_apagar_a_redacao_apaga_correcao_e_marcadores():
    marcador = _marcador(**TEXTO)
    marcador.correcao.redacao.delete()
    assert not Correcao.objects.exists()
    assert not Marcador.objects.exists()


# --------------------------------------------------------------- marcador
def test_marcador_no_texto_ou_no_pdf():
    _marcador(**TEXTO)
    _marcador(**AREA)
    assert Marcador.objects.count() == 2


@pytest.mark.parametrize(
    "campos",
    [
        {},
        {"inicio": 0},
        {**TEXTO, "pagina": 1},
        {**AREA, "altura": None},
        {**TEXTO, **AREA},
    ],
    ids=["nada", "incompleto", "texto-e-pagina", "area-incompleta", "os-dois"],
)
def test_geometria_exclusiva_e_completa(campos):
    _recusa(_marcador, **campos)


@pytest.mark.parametrize(
    "campos",
    [
        {"inicio": 5, "fim": 5},
        {"inicio": 6, "fim": 5},
    ],
)
def test_trecho_tem_fim_depois_do_inicio(campos):
    _recusa(_marcador, **campos)


@pytest.mark.parametrize(
    "mudanca",
    [
        {"pagina": 0},
        {"x": -0.1},
        {"largura": 0},
        {"x": 0.8, "largura": 0.3},
        {"y": 0.95, "altura": 0.1},
    ],
    ids=["pagina-0", "negativo", "sem-largura", "passa-direita", "passa-embaixo"],
)
def test_area_dentro_da_pagina(mudanca):
    _recusa(_marcador, **{**AREA, **mudanca})


def test_area_que_encosta_na_borda_e_aceita():
    _marcador(pagina=2, x=0.7, y=0.0, largura=0.3, altura=1.0)


def test_comentario_do_marcador_tem_limite():
    _recusa(_marcador, comentario="a" * 1001, **TEXTO)


def test_repeticao_liga_marcadores_pelo_grupo():
    grupo = uuid.uuid4()
    correcao = criar_correcao()
    for inicio in (0, 10):
        _marcador(
            correcao=correcao, tipo=tipo("repeticao"), inicio=inicio, fim=inicio + 3, grupo=grupo
        )
    assert Marcador.objects.filter(grupo=grupo).count() == 2


# ----------------------------------------------------------------- escopo
def test_professor_ve_a_correcao_das_turmas_dele():
    correcao = criar_correcao()
    assert list(Correcao.objects.visiveis_para(correcao.redacao.turma.professor)) == [correcao]
    assert not Correcao.objects.visiveis_para(criar_professor()).exists()


def test_aluno_so_ve_a_propria_correcao_concluida():
    """RN14 e RF29."""
    correcao = criar_correcao(**NOTAS)
    aluno = correcao.redacao.aluno
    assert not Correcao.objects.visiveis_para(aluno).exists()
    redacao = correcao.redacao
    redacao.status = "concluida"
    redacao.save(update_fields=["status"])
    assert list(Correcao.objects.visiveis_para(aluno)) == [correcao]
    colega = criar_redacao(atividade=redacao.atividade)
    assert not Correcao.objects.visiveis_para(colega.aluno).exists()


def test_administrador_e_anonimo_nao_veem():
    criar_correcao()
    for usuario in (criar_administrador(), AnonymousUser()):
        assert not Correcao.objects.visiveis_para(usuario).exists()
