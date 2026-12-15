"""Pedidos de acesso e de exclusão de dados atendidos pelo administrador (RF36, LGPD)."""

import io
import json
import zipfile

import pytest
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.urls import reverse

from escriba.denuncias import servicos as denuncias
from escriba.denuncias.models import Denuncia
from escriba.nucleo.models import EventoAuditoria
from escriba.redacoes.models import Redacao

from .fabricas import (
    SENHA,
    criar_administrador,
    criar_aluno,
    criar_correcao,
    criar_professor,
    criar_redacao,
    criar_turma,
)

pytestmark = pytest.mark.django_db
Usuario = get_user_model()


@pytest.fixture
def admin(entrar):
    """Administrador já reautenticado, como o allauth registra na sessão."""
    cliente = entrar(criar_administrador())
    resposta = cliente.post(reverse("account_reauthenticate"), {"password": SENHA})
    assert resposta.status_code == 302
    return cliente


def _conta(nome, pk):
    return reverse(nome, args=[pk])


def test_busca_por_email_ou_matricula_sem_dado_pessoal_no_endereco(admin):
    aluno = criar_aluno(matricula="2026INF01")
    for termo in (aluno.email.upper(), "2026 inf 01"):
        resposta = admin.post(reverse("denuncias:dados_busca"), {"termo": termo})
        assert resposta["Location"] == _conta("denuncias:dados_conta", aluno.pk)


def test_administrador_nao_e_atendido_por_aqui(admin):
    outro = criar_administrador()
    resposta = admin.post(reverse("denuncias:dados_busca"), {"termo": outro.email})
    assert resposta["Location"] == reverse("denuncias:dados_busca")
    assert admin.get(_conta("denuncias:dados_conta", outro.pk)).status_code == 404


def test_exportacao_traz_os_dados_do_aluno_e_fica_na_auditoria(admin):
    aluno = criar_aluno(criar_turma(), nome="Ana Souza")
    criar_redacao(aluno)
    nome = default_storage.save("redacoes/teste.pdf", ContentFile(b"%PDF-1.7 teste"))
    em_pdf = criar_redacao(
        aluno, formato="pdf", texto=None, pdf_nome=nome, pdf_tamanho=14, pdf_paginas=1
    )
    criar_correcao(em_pdf, comentario="Rascunho que o aluno ainda não vê.")
    denuncias.registrar(aluno, tipo="acesso_aos_dados", texto="Quero meus dados.")
    criar_redacao(criar_aluno(criar_turma(), nome="Colega Sem Relacao"))

    resposta = admin.post(_conta("denuncias:dados_baixar", aluno.pk))

    assert resposta.status_code == 200
    assert resposta["Cache-Control"] == "private, no-store"
    pacote = zipfile.ZipFile(io.BytesIO(resposta.content))
    texto = pacote.read("dados.json").decode()
    dados = json.loads(texto)
    assert dados["cadastro"]["email"] == aluno.email
    assert len(dados["redacoes"]) == 2
    assert pacote.read(f"redacoes/redacao-{em_pdf.pk}.pdf") == b"%PDF-1.7 teste"
    assert dados["denuncias_e_pedidos"][0]["relato"] == "Quero meus dados."
    assert "Rascunho que o aluno" not in texto
    assert "Colega Sem Relacao" not in texto
    assert EventoAuditoria.objects.get(tipo="dados_exportados").alvo_id == aluno.pk


def test_exclusao_exige_o_email_e_apaga_a_conta(admin):
    aluno = criar_aluno(criar_turma())
    criar_redacao(aluno)
    url = _conta("denuncias:dados_conta", aluno.pk)

    resposta = admin.post(url, {"email": "errado@exemplo.com", "confirmo": "on"})
    assert "email" in resposta.context["form"].errors
    assert Usuario.objects.filter(pk=aluno.pk).exists()

    resposta = admin.post(url, {"email": aluno.email, "confirmo": "on"})
    assert resposta["Location"] == reverse("denuncias:fila")
    assert not Usuario.objects.filter(pk=aluno.pk).exists()
    assert not Redacao.objects.exists()
    evento = EventoAuditoria.objects.get(tipo="conta_excluida")
    assert evento.alvo_id == aluno.pk
    assert evento.ator_id != aluno.pk


def test_pedido_pendente_pode_ser_respondido_depois_da_exclusao(
    admin, mailoutbox, django_capture_on_commit_callbacks
):
    aluno = criar_aluno(nome="Ana Souza")
    email = aluno.email
    pedido = denuncias.registrar(aluno, tipo="exclusao_da_conta", texto="Apaguem.")
    admin.post(_conta("denuncias:dados_conta", aluno.pk), {"email": email, "confirmo": "on"})
    pedido = Denuncia.objects.get(pk=pedido.pk)
    assert (pedido.autor, pedido.nome, pedido.email) == (None, "Ana Souza", email)

    with django_capture_on_commit_callbacks(execute=True):
        admin.post(
            _conta("denuncias:tratar", pedido.pk),
            {"acao": "responder", "resposta": "Conta excluída."},
        )
    assert mailoutbox[-1].to == [email]


def test_professor_e_anonimizado(admin):
    professor = criar_professor(nome="Paula")
    turma = criar_turma(professor)
    url = _conta("denuncias:dados_conta", professor.pk)
    admin.post(url, {"email": professor.email, "confirmo": "on"})
    professor.refresh_from_db()
    turma.refresh_from_db()
    assert professor.nome == "Conta excluída"
    assert turma.arquivada_em is not None
    assert admin.get(url).status_code == 404


def test_correcao_de_nome_e_matricula_fica_na_auditoria_sem_os_valores(admin):
    aluno = criar_aluno(nome="Ana Silvaa", matricula="2026INF01")
    url = _conta("denuncias:dados_corrigir", aluno.pk)
    assert "Ana Silvaa" in admin.get(url).content.decode()
    resposta = admin.post(url, {"nome": "  Ana   Silva ", "matricula": "2026 inf 02"})
    assert resposta["Location"] == _conta("denuncias:dados_conta", aluno.pk)
    aluno.refresh_from_db()
    assert (aluno.nome, aluno.matricula) == ("Ana Silva", "2026INF02")
    evento = EventoAuditoria.objects.get(tipo="dados_corrigidos")
    assert (evento.alvo_id, evento.dados) == (aluno.pk, {"nome": 1, "matricula": 1})
    assert "Ana" not in str(evento.dados)


def test_correcao_sem_mudanca_nao_gera_evento(admin):
    aluno = criar_aluno(nome="Ana", matricula="2026INF01")
    admin.post(
        _conta("denuncias:dados_corrigir", aluno.pk), {"nome": "Ana", "matricula": "2026inf01"}
    )
    assert not EventoAuditoria.objects.filter(tipo="dados_corrigidos").exists()


def test_correcao_recusa_matricula_de_outra_conta_e_campo_vazio(admin):
    outro = criar_aluno(matricula="2026INF09")
    aluno = criar_aluno(nome="Ana", matricula="2026INF01")
    url = _conta("denuncias:dados_corrigir", aluno.pk)
    em_uso = admin.post(url, {"nome": "Ana", "matricula": outro.matricula})
    assert "Já existe uma conta com esta matrícula." in em_uso.content.decode()
    vazio = admin.post(url, {"nome": "   ", "matricula": "2026INF01"})
    assert vazio.status_code == 200
    aluno.refresh_from_db()
    assert (aluno.nome, aluno.matricula) == ("Ana", "2026INF01")


def test_correcao_nao_alcanca_administrador(admin):
    outro = criar_administrador()
    resposta = admin.post(
        _conta("denuncias:dados_corrigir", outro.pk), {"nome": "X", "matricula": "1"}
    )
    assert resposta.status_code == 404


def test_atendimento_exige_reautenticacao(entrar):
    cliente = entrar(criar_administrador())
    resposta = cliente.get(reverse("denuncias:dados_busca"))
    assert resposta.status_code == 302
    assert reverse("account_reauthenticate") in resposta["Location"]
