"""Resumo diário das redações novas ao professor (ADR 0057)."""

from datetime import timedelta
from unittest import mock

import pytest
from django.core.management import CommandError, call_command
from django.utils import timezone

from escriba.redacoes.models import Redacao, Status
from escriba.redacoes.servicos import enviar_resumos_diarios

from .fabricas import criar_redacao, criar_turma

pytestmark = pytest.mark.django_db


def test_um_email_por_professor_com_as_contagens(mailoutbox, settings):
    settings.SITE_URL = "https://escriba.exemplo"
    primeira = criar_redacao()
    atividade, turma = primeira.atividade, primeira.turma
    segunda = criar_redacao(atividade=atividade, turma=turma)
    outra = criar_redacao()

    assert enviar_resumos_diarios() == (2, 0)

    email = next(m for m in mailoutbox if m.to == [turma.professor.email])
    assert email.subject == "[Escriba] 2 redações novas"
    html = email.alternatives[0].content
    for corpo in (email.body, html):
        assert atividade.tema in corpo
        assert turma.nome in corpo
        assert "2 redações" in corpo
        assert "https://escriba.exemplo/redacoes/" in corpo
        # Nem o nome do aluno nem dados de outro professor.
        assert segunda.aluno.nome not in corpo
        assert outra.turma.nome not in corpo
    assert len(mailoutbox) == 2


def test_cada_redacao_entra_num_resumo_so(mailoutbox):
    redacao = criar_redacao()
    enviar_resumos_diarios()
    assert enviar_resumos_diarios() == (0, 0)

    criar_redacao(atividade=redacao.atividade, turma=redacao.turma)
    assert enviar_resumos_diarios() == (1, 0)
    assert mailoutbox[-1].subject == "[Escriba] 1 redação nova"


def test_reescrita_e_contada_a_parte(mailoutbox):
    base = criar_redacao(status=Status.CONCLUIDA)
    criar_redacao(aluno=base.aluno, atividade=base.atividade, turma=base.turma, versao=2)
    enviar_resumos_diarios()
    assert "1 reescrita" in mailoutbox[0].body
    assert "1 redação\n" not in mailoutbox[0].body


def test_fica_de_fora_o_que_ja_esta_em_correcao_ou_e_antigo(mailoutbox):
    criar_redacao(status=Status.EM_CORRECAO)
    antiga = timezone.now() - timedelta(days=8)
    criar_redacao(primeiro_envio_em=antiga, enviado_em=antiga)
    assert enviar_resumos_diarios() == (0, 0)
    assert not mailoutbox


def test_professor_inativo_nao_recebe(mailoutbox):
    turma = criar_turma()
    criar_redacao(turma=turma)
    turma.professor.is_active = False
    turma.professor.save()
    assert enviar_resumos_diarios() == (0, 0)
    assert not mailoutbox


def test_falha_no_envio_tenta_de_novo_na_proxima(mailoutbox):
    criar_redacao()
    falha = mock.patch("escriba.redacoes.servicos.enviar_email", side_effect=OSError("sem rede"))
    with falha, pytest.raises(CommandError):
        call_command("enviar_resumo_diario")
    assert not Redacao.objects.filter(resumo_em__isnull=False).exists()

    call_command("enviar_resumo_diario")
    assert len(mailoutbox) == 1


def test_dry_run_so_conta(mailoutbox, capsys):
    criar_redacao()
    call_command("enviar_resumo_diario", "--dry-run")
    assert "1 email(s) seriam enviados." in capsys.readouterr().out
    assert not mailoutbox
    assert not Redacao.objects.filter(resumo_em__isnull=False).exists()
