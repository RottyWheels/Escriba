"""Cache do navegador, auditoria e exportação de dados (ADR 0067)."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from escriba.atividades.models import PrazoIndividual
from escriba.atividades.servicos import dados_do_usuario
from escriba.nucleo.models import EventoAuditoria, TipoEvento

from .fabricas import (
    SENHA,
    ativar_mfa,
    criar_administrador,
    criar_aluno,
    criar_atividade,
    criar_correcao,
    criar_professor,
    criar_redacao_vencida,
)

pytestmark = pytest.mark.django_db


def test_paginas_nao_ficam_no_cache_do_navegador(client, entrar):
    assert client.get(reverse("inicio"))["Cache-Control"] == "private, no-store"
    assert "no-store" in client.get(reverse("account_login"))["Cache-Control"]
    cliente = entrar(criar_aluno())
    resposta = cliente.get(reverse("contas:painel"), follow=True)
    assert resposta["Cache-Control"] == "private, no-store"
    assert not resposta.has_header("Clear-Site-Data")


def test_sair_manda_o_navegador_apagar_o_que_guardou(entrar):
    cliente = entrar(criar_aluno())
    resposta = cliente.post(reverse("account_logout"))
    assert resposta["Clear-Site-Data"] == '"storage"'


@pytest.mark.parametrize(
    "rota",
    [
        "denuncias:dados_conta",
        "denuncias:dados_corrigir",
        "contas:aluno_turmas",
        "contas:conta_redefinir_mfa",
        "contas:conta_verificar_email",
    ],
)
def test_telas_com_o_cadastro_de_uma_conta_vao_para_a_auditoria(entrar, rota):
    aluno = criar_aluno()
    if rota == "contas:conta_redefinir_mfa":
        ativar_mfa(aluno)
    if rota == "contas:conta_verificar_email":
        aluno.emailaddress_set.update(verified=False)
    cliente = entrar(criar_administrador())
    cliente.post(reverse("account_reauthenticate"), {"password": SENHA})

    resposta = cliente.get(reverse(rota, args=[aluno.pk]))

    assert resposta.status_code == 200
    evento = EventoAuditoria.objects.get(tipo=TipoEvento.CONTA_CONSULTADA)
    assert evento.alvo_id == aluno.pk


def test_professor_ler_o_resultado_vai_para_a_auditoria(entrar):
    redacao = criar_redacao_vencida()
    criar_correcao(redacao, concluida_em=timezone.now(), **{f"nota_c{i}": 160 for i in range(1, 6)})
    redacao.status = "concluida"
    redacao.save(update_fields=["status"])
    cliente = entrar(redacao.turma.professor)

    resposta = cliente.get(reverse("correcao:resultado", args=[redacao.pk]))

    assert resposta.status_code == 200
    assert EventoAuditoria.objects.filter(tipo=TipoEvento.REDACAO_ACESSADA).count() == 1


def test_exportacao_nao_revela_o_tema_de_atividade_que_nao_comecou():
    professor = criar_professor()
    aberta = criar_atividade(professor, tema="Já começou")
    futura = criar_atividade(
        professor,
        tema="Tema secreto",
        inicio_em=timezone.now() + timedelta(days=2),
        prazo_em=timezone.now() + timedelta(days=9),
    )
    aluno = criar_aluno()
    for atividade in (aberta, futura):
        PrazoIndividual.objects.create(
            atividade=atividade, aluno=aluno, prazo_em=atividade.prazo_em + timedelta(days=1)
        )

    dados, _arquivos = dados_do_usuario(aluno.pk)

    assert [p["tema"] for p in dados["prazos_estendidos"]] == ["Já começou", None]
