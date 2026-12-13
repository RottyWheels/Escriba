"""Redações: restrições do banco, gatilho do conteúdo congelado (ADR 0018) e escopo
`visiveis_para` (ADR 0017)."""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from escriba.redacoes.models import TAMANHO_MAXIMO_TEXTO, Formato, Redacao, Status

from .fabricas import (
    criar_administrador,
    criar_aluno,
    criar_atividade,
    criar_professor,
    criar_redacao,
    criar_turma,
)

pytestmark = pytest.mark.django_db
PDF = {
    "formato": Formato.PDF,
    "pdf_nome": "redacoes/x.pdf",
    "pdf_tamanho": 100,
    "pdf_paginas": 1,
}


def _recusa(**campos):
    with pytest.raises(IntegrityError), transaction.atomic():
        criar_redacao(**campos)


# ------------------------------------------------------------- restrições
def test_aceita_texto_ou_pdf():
    criar_redacao()
    criar_redacao(**PDF)
    assert Redacao.objects.count() == 2


def test_texto_e_pdf_juntos_sao_recusados():
    _recusa(texto="Texto", **PDF)


def test_texto_vazio_ou_ausente_e_recusado():
    _recusa(texto="")
    _recusa(texto=None)


def test_pdf_incompleto_e_recusado():
    _recusa(**{**PDF, "pdf_paginas": None})
    _recusa(**{**PDF, "pdf_paginas": 0})
    _recusa(formato=Formato.TEXTO, texto="Texto", pdf_nome="redacoes/x.pdf")


def test_formato_e_status_validos():
    _recusa(formato="docx", texto="Texto")
    _recusa(status="rascunho")


def test_tamanho_maximo_do_texto():
    criar_redacao(texto="a" * TAMANHO_MAXIMO_TEXTO)
    _recusa(texto="a" * (TAMANHO_MAXIMO_TEXTO + 1))


def test_hash_tem_64_hexadecimais():
    _recusa(hash_conteudo="abc")
    _recusa(hash_conteudo="G" * 64)


def test_primeiro_envio_nao_vem_depois_do_ultimo():
    redacao = criar_redacao()
    _recusa(primeiro_envio_em=redacao.enviado_em.replace(year=2100))


def test_uma_redacao_por_aluno_por_atividade():
    """RN06."""
    redacao = criar_redacao()
    _recusa(aluno=redacao.aluno, atividade=redacao.atividade)


def test_aluno_com_redacao_nao_e_apagado_por_fora():
    """PROTECT: a conta só sai pelo gancho, que apaga também os PDFs."""
    redacao = criar_redacao()
    with pytest.raises(ProtectedError), transaction.atomic():
        redacao.aluno.delete()


# -------------------------------------------------------------- gatilho
def _atualizar(redacao, **campos):
    with transaction.atomic():
        Redacao.objects.filter(pk=redacao.pk).update(**campos)


def test_conteudo_muda_enquanto_aguarda_correcao():
    redacao = criar_redacao()
    _atualizar(redacao, texto="Texto novo")
    _atualizar(
        redacao, formato=Formato.PDF, texto=None, **{k: v for k, v in PDF.items() if k != "formato"}
    )
    redacao.refresh_from_db()
    assert redacao.formato == Formato.PDF


@pytest.mark.parametrize("status", [Status.EM_CORRECAO, Status.CONCLUIDA])
@pytest.mark.parametrize(
    "mudanca",
    [
        {"texto": "Texto novo"},
        {"hash_conteudo": "f" * 64},
        {
            "formato": Formato.PDF,
            "texto": None,
            "pdf_nome": "a.pdf",
            "pdf_tamanho": 1,
            "pdf_paginas": 1,
        },
    ],
    ids=["texto", "hash", "formato"],
)
def test_conteudo_congela_depois_que_a_correcao_comeca(status, mudanca):
    """RS02: reenviar nunca troca o que o professor corrige."""
    redacao = criar_redacao(status=status)
    with pytest.raises(IntegrityError, match="RS02"):
        _atualizar(redacao, **mudanca)


def test_status_avanca_sem_mexer_no_conteudo():
    redacao = criar_redacao()
    _atualizar(redacao, status=Status.EM_CORRECAO)
    _atualizar(redacao, status=Status.CONCLUIDA)
    redacao.refresh_from_db()
    assert redacao.status == Status.CONCLUIDA


@pytest.mark.parametrize("campo", ["aluno", "atividade", "turma", "primeiro_envio_em"])
def test_turma_aluno_atividade_e_primeiro_envio_sao_imutaveis(campo):
    redacao = criar_redacao()
    outra = criar_redacao()
    valor = getattr(outra, campo)
    with pytest.raises(IntegrityError, match="imutáveis"):
        _atualizar(redacao, **{campo: valor})


def test_redacao_corrigida_pode_ser_apagada():
    """A exclusão da conta (LGPD) apaga a redação em qualquer status."""
    redacao = criar_redacao(status=Status.CONCLUIDA)
    redacao.delete()
    assert not Redacao.objects.exists()


# --------------------------------------------------------------- escopo
def test_aluno_ve_so_as_proprias_de_qualquer_turma():
    redacao = criar_redacao()
    aluno = redacao.aluno
    criar_redacao(atividade=redacao.atividade)  # colega
    # O aluno sai da turma: a redação continua dele.
    aluno.turma = None
    aluno.turma_aprovada_em = None
    aluno.save()
    assert list(Redacao.objects.visiveis_para(aluno)) == [redacao]


def test_professor_ve_as_da_turma_gravada_e_segue_o_professor_atual():
    """Regra decidida 4 do ADR 0018."""
    redacao = criar_redacao()
    turma = redacao.turma
    professor_antigo = turma.professor
    assert list(Redacao.objects.visiveis_para(professor_antigo)) == [redacao]
    novo = criar_professor()
    turma.professor = novo
    turma.save()
    assert not Redacao.objects.visiveis_para(professor_antigo).exists()
    assert list(Redacao.objects.visiveis_para(novo)) == [redacao]


def test_aluno_que_troca_de_turma_nao_leva_a_redacao_para_o_professor_novo():
    redacao = criar_redacao()
    aluno = redacao.aluno
    outra = criar_turma()
    aluno.turma = outra
    aluno.save()
    assert not Redacao.objects.visiveis_para(outra.professor).exists()
    assert Redacao.objects.visiveis_para(redacao.turma.professor).exists()


def test_administrador_professor_pendente_e_anonimo_nao_veem_nada():
    """ADR 0017 e RNF14: o administrador não vê redações."""
    criar_redacao()
    for usuario in (criar_administrador(), criar_professor(aprovado=False), AnonymousUser()):
        assert not Redacao.objects.visiveis_para(usuario).exists()


def test_outro_professor_nao_ve():
    criar_redacao()
    turma = criar_turma()
    criar_atividade(turma.professor, turmas=[turma])
    criar_aluno(turma)
    assert not Redacao.objects.visiveis_para(turma.professor).exists()
