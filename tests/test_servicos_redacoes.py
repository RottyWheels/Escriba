"""Serviços do módulo redacoes: envio, prazo, PDFs, auditoria e exclusão de conta."""

from datetime import timedelta
from pathlib import Path

import pytest
from django.db import IntegrityError
from django.utils import timezone

from escriba.atividades import servicos as atividades
from escriba.contas.servicos import excluir_conta, excluir_turma
from escriba.nucleo.models import EventoAuditoria, TipoEvento
from escriba.redacoes import servicos
from escriba.redacoes.models import Formato, Redacao, Status
from escriba.redacoes.servicos import ErroDeRegra

from . import pdfs
from .fabricas import (
    criar_aluno,
    criar_atividade,
    criar_professor,
    criar_redacao,
    criar_redacao_vencida,
    criar_turma,
    vincular,
)
from .regras import erro_de_regra

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def pasta_de_arquivos(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def _arquivos(pasta: Path) -> list[str]:
    return sorted(p.name for p in pasta.rglob("*.pdf"))


@pytest.fixture
def cenario():
    turma = criar_turma()
    atividade = criar_atividade(turma.professor, turmas=[turma])
    return {"turma": turma, "atividade": atividade, "aluno": criar_aluno(turma)}


# ------------------------------------------------------------------ texto
def test_primeiro_envio_em_texto(cenario):
    """RF15 e RN07."""
    redacao = servicos.enviar(cenario["aluno"], cenario["atividade"], texto="  Minha redação.\r\n")
    assert redacao.formato == Formato.TEXTO
    assert redacao.texto == "Minha redação."
    assert redacao.turma == cenario["turma"]
    assert redacao.status == Status.AGUARDANDO
    assert redacao.primeiro_envio_em == redacao.enviado_em
    assert len(redacao.hash_conteudo) == 64


def test_texto_fica_em_nfc():
    """Os marcadores contam os caracteres sobre o texto em NFC (ADR 0018)."""
    redacao = criar_redacao()
    aluno, atividade = redacao.aluno, redacao.atividade
    decomposto = "é"  # "é" em dois code points
    editada = servicos.enviar(aluno, atividade, texto=decomposto)
    assert editada.texto == "é"


def test_edicao_substitui_o_texto_e_guarda_o_primeiro_envio(cenario):
    """RF16, RN06 e RN07."""
    primeira = servicos.enviar(cenario["aluno"], cenario["atividade"], texto="Versão 1")
    segunda = servicos.enviar(cenario["aluno"], cenario["atividade"], texto="Versão 2")
    assert segunda.pk == primeira.pk
    assert Redacao.objects.count() == 1
    assert segunda.texto == "Versão 2"
    assert segunda.primeiro_envio_em == primeira.primeiro_envio_em
    assert segunda.enviado_em >= primeira.enviado_em


@pytest.mark.parametrize(
    ("argumentos", "mensagem"),
    [
        ({}, "um dos dois"),
        ({"texto": "a", "arquivo": pdfs.arquivo(b"%PDF-")}, "um dos dois"),
        ({"texto": "   \n "}, "Escreva a redação"),
        ({"texto": "a" * (servicos.TAMANHO_MAXIMO_TEXTO + 1)}, "passa de 20000"),
    ],
    ids=["nada", "os-dois", "vazio", "longo"],
)
def test_envio_invalido(cenario, argumentos, mensagem):
    with pytest.raises(ErroDeRegra, match=mensagem):
        servicos.enviar(cenario["aluno"], cenario["atividade"], **argumentos)
    assert not Redacao.objects.exists()


# ------------------------------------------------------------ prazo e turma
def _atividade(turma, *, inicio, prazo):
    agora = timezone.now()
    return criar_atividade(
        turma.professor, turmas=[turma], inicio_em=agora + inicio, prazo_em=agora + prazo
    )


def test_envio_depois_do_prazo_e_recusado(cenario):
    """RN05 e RS01: o prazo é conferido no servidor."""
    encerrada = _atividade(cenario["turma"], inicio=timedelta(days=-2), prazo=timedelta(seconds=-1))
    with pytest.raises(ErroDeRegra, match="prazo"):
        servicos.enviar(cenario["aluno"], encerrada, texto="Atrasada")


def test_edicao_depois_do_prazo_e_recusada(cenario):
    redacao = servicos.enviar(cenario["aluno"], cenario["atividade"], texto="No prazo")
    atividade = cenario["atividade"]
    atividade.prazo_em = timezone.now() - timedelta(seconds=1)
    atividade.inicio_em = atividade.prazo_em - timedelta(days=1)
    atividade.save()
    with pytest.raises(ErroDeRegra, match="prazo"):
        servicos.enviar(cenario["aluno"], atividade, texto="Fora do prazo")
    redacao.refresh_from_db()
    assert redacao.texto == "No prazo"


def test_envio_antes_do_inicio_e_recusado(cenario):
    """A atividade agendada nem aparece para o aluno."""
    agendada = _atividade(cenario["turma"], inicio=timedelta(days=1), prazo=timedelta(days=2))
    with erro_de_regra("atividade_de_outra_turma"):
        servicos.enviar(cenario["aluno"], agendada, texto="Cedo demais")


def test_atividade_de_outra_turma_e_recusada(cenario):
    de_outra = criar_atividade()
    with erro_de_regra("atividade_de_outra_turma"):
        servicos.enviar(cenario["aluno"], de_outra, texto="Intrometida")


@pytest.mark.parametrize("perfil", ["pendente", "sem_turma", "professor"])
def test_so_aluno_aprovado_envia(cenario, perfil):
    usuario = {
        "pendente": lambda: criar_aluno(cenario["turma"], aprovado=False),
        "sem_turma": criar_aluno,
        "professor": lambda: cenario["turma"].professor,
    }[perfil]()
    with erro_de_regra("sem_permissao"):
        servicos.enviar(usuario, cenario["atividade"], texto="Texto")


def test_turma_gravada_nao_muda_quando_o_aluno_troca_de_turma(cenario):
    """A atividade também é da turma nova; a redação continua com a turma do primeiro
    envio, e o professor dela continua vendo (ADR 0018)."""
    aluno, atividade = cenario["aluno"], cenario["atividade"]
    servicos.enviar(aluno, atividade, texto="Primeira turma")
    nova = criar_turma()
    atividade.turmas.add(nova)
    aluno.vinculos.all().delete()
    vincular(aluno, nova)
    redacao = servicos.enviar(aluno, atividade, texto="Editada na turma nova")
    assert redacao.turma == cenario["turma"]


# ------------------------------------------------------------- correção
@pytest.mark.parametrize("status", [Status.EM_CORRECAO, Status.CONCLUIDA])
def test_reenvio_depois_da_correcao_e_recusado(status):
    """RS02: reenviar nunca apaga correção."""
    redacao = criar_redacao(status=status)
    with erro_de_regra("correcao_iniciada"):
        servicos.enviar(redacao.aluno, redacao.atividade, texto="Por cima da correção")
    redacao.refresh_from_db()
    assert redacao.texto == "Texto da redação."


def test_envio_simultaneo_vira_edicao(cenario, monkeypatch):
    """Se outro envio cria a linha entre a busca e a gravação, o UNIQUE recusa a
    segunda criação e o serviço edita a que já existe."""
    aluno, atividade = cenario["aluno"], cenario["atividade"]
    existente = criar_redacao(aluno, atividade)
    travar = servicos._travar
    chamadas = []

    def travar_atrasado(*argumentos):
        # A primeira busca não vê a linha que o outro envio acabou de criar.
        chamadas.append(argumentos)
        return None if len(chamadas) == 1 else travar(*argumentos)

    monkeypatch.setattr(servicos, "_travar", travar_atrasado)
    redacao = servicos.enviar(aluno, atividade, texto="Venceu a corrida")
    assert redacao.pk == existente.pk
    assert redacao.texto == "Venceu a corrida"
    assert len(chamadas) == 2


# -------------------------------------------------------------------- PDF
def test_envio_em_pdf_guarda_so_a_versao_sanitizada(cenario, pasta_de_arquivos):
    """RF31 e ADR 0017."""
    redacao = servicos.enviar(
        cenario["aluno"], cenario["atividade"], arquivo=pdfs.arquivo(pdfs.malicioso())
    )
    assert redacao.formato == Formato.PDF
    assert redacao.texto is None
    assert redacao.pdf_paginas == 2
    assert redacao.pdf_nome.startswith("redacoes/")
    assert redacao.pdf_nome.endswith(".pdf")
    with servicos.abrir_pdf(redacao) as arquivo:
        guardado = arquivo.read()
    assert pdfs.proibicoes(guardado) == []
    assert redacao.pdf_tamanho == len(guardado)
    assert _arquivos(pasta_de_arquivos) == [Path(redacao.pdf_nome).name]


def test_pdf_novo_substitui_o_antigo_e_apaga_depois_do_commit(
    cenario, pasta_de_arquivos, django_capture_on_commit_callbacks
):
    aluno, atividade = cenario["aluno"], cenario["atividade"]
    primeiro = servicos.enviar(aluno, atividade, arquivo=pdfs.arquivo(pdfs.simples()))
    nome_antigo = primeiro.pdf_nome
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        segundo = servicos.enviar(aluno, atividade, arquivo=pdfs.arquivo(pdfs.simples(2)))
    # Antes do commit os dois existem: se a transação falhasse, o antigo ficaria.
    assert len(_arquivos(pasta_de_arquivos)) == 2
    for callback in callbacks:
        callback()
    assert _arquivos(pasta_de_arquivos) == [Path(segundo.pdf_nome).name]
    assert segundo.pdf_nome != nome_antigo


def test_trocar_pdf_por_texto_apaga_o_pdf(
    cenario, pasta_de_arquivos, django_capture_on_commit_callbacks
):
    aluno, atividade = cenario["aluno"], cenario["atividade"]
    servicos.enviar(aluno, atividade, arquivo=pdfs.arquivo(pdfs.simples()))
    with django_capture_on_commit_callbacks(execute=True):
        redacao = servicos.enviar(aluno, atividade, texto="Agora em texto")
    assert redacao.formato == Formato.TEXTO
    assert redacao.pdf_nome is None
    assert _arquivos(pasta_de_arquivos) == []


def test_pdf_recusado_nao_deixa_arquivo(cenario, pasta_de_arquivos):
    with erro_de_regra("pdf_invalido"):
        servicos.enviar(cenario["aluno"], cenario["atividade"], arquivo=pdfs.arquivo(b"MZ"))
    assert _arquivos(pasta_de_arquivos) == []


def test_falha_na_gravacao_apaga_o_pdf_novo(cenario, pasta_de_arquivos, monkeypatch):
    def falhar(*_args):
        raise IntegrityError("falha simulada")

    monkeypatch.setattr(servicos, "_gravar", falhar)
    with pytest.raises(IntegrityError):
        servicos.enviar(
            cenario["aluno"], cenario["atividade"], arquivo=pdfs.arquivo(pdfs.simples())
        )
    assert _arquivos(pasta_de_arquivos) == []


def test_pdf_depois_do_prazo_nao_deixa_arquivo(cenario, pasta_de_arquivos):
    encerrada = _atividade(cenario["turma"], inicio=timedelta(days=-2), prazo=timedelta(seconds=-1))
    with pytest.raises(ErroDeRegra, match="prazo"):
        servicos.enviar(cenario["aluno"], encerrada, arquivo=pdfs.arquivo(pdfs.simples()))
    assert _arquivos(pasta_de_arquivos) == []


# -------------------------------------------------------------- políticas
def test_pode_corrigir_e_do_professor_atual_da_turma_gravada():
    redacao = criar_redacao_vencida()
    professor = redacao.turma.professor
    assert servicos.pode_corrigir(professor, redacao)
    assert not servicos.pode_corrigir(criar_professor(), redacao)
    assert not servicos.pode_corrigir(redacao.aluno, redacao)
    novo = criar_professor()
    redacao.turma.professor = novo
    redacao.turma.save()
    assert servicos.pode_corrigir(novo, redacao)
    assert not servicos.pode_corrigir(professor, redacao)


def test_redacoes_visiveis_para_usa_o_escopo():
    redacao = criar_redacao()
    assert list(servicos.redacoes_visiveis_para(redacao.aluno)) == [redacao]


# ------------------------------------------------------------- auditoria
def _eventos(tipo):
    return EventoAuditoria.objects.filter(tipo=tipo)


def test_acesso_do_professor_e_registrado_e_o_do_aluno_nao():
    """ADR 0007 e 0020."""
    redacao = criar_redacao()
    servicos.registrar_acesso(redacao.aluno, redacao)
    assert not _eventos(TipoEvento.REDACAO_ACESSADA).exists()
    professor = redacao.turma.professor
    servicos.registrar_acesso(professor, redacao)
    evento = _eventos(TipoEvento.REDACAO_ACESSADA).get()
    assert (evento.ator_id, evento.alvo_id, evento.alvo_tipo) == (
        professor.pk,
        redacao.pk,
        "redacoes.redacao",
    )


def test_todo_acesso_ao_pdf_e_registrado():
    """ADR 0017."""
    redacao = criar_redacao()
    servicos.registrar_acesso_ao_pdf(redacao.aluno, redacao)
    servicos.registrar_acesso_ao_pdf(redacao.turma.professor, redacao)
    assert _eventos(TipoEvento.REDACAO_PDF_ACESSADO).count() == 2


# ------------------------------------------------------------------ LGPD
def test_excluir_aluno_apaga_redacoes_e_pdfs_sem_orfaos(
    cenario, pasta_de_arquivos, django_capture_on_commit_callbacks
):
    """ADR 0018: a conta leva as redações e os arquivos, sem sobrar nada."""
    aluno = cenario["aluno"]
    servicos.enviar(aluno, cenario["atividade"], arquivo=pdfs.arquivo(pdfs.simples()))
    outra = criar_atividade(cenario["turma"].professor, turmas=[cenario["turma"]])
    servicos.enviar(aluno, outra, texto="Em texto")
    colega = criar_aluno(cenario["turma"])
    da_colega = servicos.enviar(colega, outra, arquivo=pdfs.arquivo(pdfs.simples()))
    with django_capture_on_commit_callbacks(execute=True):
        excluir_conta(aluno)
    assert list(Redacao.objects.all()) == [da_colega]
    assert _arquivos(pasta_de_arquivos) == [Path(da_colega.pdf_nome).name]


def test_excluir_aluno_com_redacao_corrigida(django_capture_on_commit_callbacks):
    redacao = criar_redacao(status=Status.CONCLUIDA)
    with django_capture_on_commit_callbacks(execute=True):
        excluir_conta(redacao.aluno)
    assert not Redacao.objects.exists()


def test_excluir_professor_mantem_as_redacoes_dos_alunos():
    """O professor é anonimizado; as redações dos alunos ficam."""
    redacao = criar_redacao()
    excluir_conta(redacao.turma.professor)
    assert Redacao.objects.filter(pk=redacao.pk).exists()


def test_turma_com_redacoes_nao_e_excluida():
    """Os alunos saíram, mas as redações guardam a turma do envio."""
    redacao = criar_redacao()
    aluno = redacao.aluno
    aluno.vinculos.all().delete()
    with erro_de_regra("turma_com_redacoes"):
        excluir_turma(redacao.turma)


def test_aluno_em_duas_turmas_envia_uma_vez_e_a_primeira_fica_gravada(cenario):
    """ADR 0049: a mesma atividade nas duas turmas; a redação fica na que o aprovou antes."""
    aluno, atividade = cenario["aluno"], cenario["atividade"]
    outra = criar_turma(cenario["turma"].professor)
    atividade.turmas.add(outra)
    vincular(aluno, outra)
    redacao = servicos.enviar(aluno, atividade, texto="Uma só")
    assert redacao.turma == cenario["turma"]
    assert list(atividades.atividades_visiveis_para(aluno)) == [atividade]


def test_aluno_envia_nas_atividades_de_cada_turma(cenario):
    aluno = cenario["aluno"]
    outra = criar_turma()
    vincular(aluno, outra)
    atividade = criar_atividade(outra.professor, turmas=[outra])
    redacao = servicos.enviar(aluno, atividade, texto="Na segunda turma")
    assert redacao.turma == outra
