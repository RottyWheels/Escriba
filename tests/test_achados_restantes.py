"""Correções do ADR 0069."""

import io
import zipfile

import pikepdf
import pytest
from allauth.account.models import EmailAddress
from django.conf import settings
from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from escriba.contas import servicos as contas
from escriba.contas.formularios import FormularioDeCadastro
from escriba.contas.models import nome_invalido
from escriba.correcao import planilha
from escriba.correcao.models import Correcao, Marcador
from escriba.nucleo.models import EventoAuditoria, TipoEvento
from escriba.redacoes import pdf

from . import pdfs
from .fabricas import (
    criar_administrador,
    criar_aluno,
    criar_professor,
    criar_redacao_vencida,
    tipo,
)
from .test_telas_correcao import _redacao_em_pdf, _url

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def pasta_de_arquivos(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


# ------------------------------------------------------------------ planilha
def test_planilha_abre_com_caractere_fora_do_xml_e_nao_decodifica_escape():
    linha = {
        "turma": "T\ufffe",
        "turma_id": 1,
        "aluno": "_x003D_1+1 _x0041_x0042_",
        "aluno_id": 1,
        "matricula": "A\uffff1",
        "tema": "tema",
        "atividade_id": 1,
        "prazo_em": timezone.now(),
        "concluida_em": timezone.now(),
        "competencias": [200] * 5,
        "final": 1000,
    }
    conteudo = planilha.montar([linha])
    with zipfile.ZipFile(io.BytesIO(conteudo)) as arquivo:
        partes = [n for n in arquivo.namelist() if n.endswith(".xml")]
        texto = b"".join(arquivo.read(p) for p in partes).decode()
    assert load_workbook(io.BytesIO(conteudo)).active.max_row == 2  # abre sem erro
    assert "_x005F_x003D_1+1 _x005F_x0041_x005F_x0042_" in texto


@pytest.mark.parametrize("nome", ["=1+1", "@ana", "Ana\ufffe", "Ana\x07"])
def test_nome_invalido(nome):
    assert nome_invalido(nome)
    assert "nome" in FormularioDeCadastro(data={"nome": nome}).errors


@pytest.mark.parametrize("nome", ["Ana Maria", "João d'Ávila", "Anne-Marie", "李"])
def test_nome_comum_passa(nome):
    assert not nome_invalido(nome)


def test_matricula_com_arroba_e_recusada():
    assert "matricula" in FormularioDeCadastro(data={"matricula": "a@b.c"}).errors


def test_busca_prefere_o_email_a_matricula():
    admin = criar_administrador()
    criar_aluno(matricula="ALVO@EXEMPLO.EDU.BR", email="impostor@exemplo.edu.br")
    alvo = criar_aluno(email="alvo@exemplo.edu.br")
    assert contas.buscar_conta(admin, "alvo@exemplo.edu.br") == alvo


# ---------------------------------------------------------- fila de professor
def test_professor_so_entra_na_fila_depois_de_confirmar_o_email(entrar):
    admin = criar_administrador()
    professor = criar_professor(aprovado=False, matricula="7654321")
    EmailAddress.objects.filter(user=professor).update(verified=False)
    cliente = entrar(admin)
    url = reverse("contas:professores_pendentes")
    assert not cliente.get(url).context["professores"]
    contas.verificar_email(admin, professor)
    assert list(cliente.get(url).context["professores"]) == [professor]


def test_fila_de_professores_tem_paginas(entrar):
    for _ in range(26):
        criar_professor(aprovado=False)
    cliente = entrar(criar_administrador())
    resposta = cliente.get(reverse("contas:professores_pendentes"), {"page": 2})
    assert len(resposta.context["professores"]) == 1
    painel = cliente.get(reverse("contas:painel"))
    assert painel.context["total_pendentes"] == 26
    assert len(painel.context["professores"]) == 25


# ------------------------------------------------------------ cache e trilha
def test_contadores_nao_sao_expulsos_com_300_entradas():
    cache.set("primeiro", 1, 600)
    for n in range(400):
        cache.set(f"outro-{n}", n, 600)
    assert cache.get("primeiro") == 1
    assert settings.CACHES["default"]["OPTIONS"]["MAX_ENTRIES"] >= 100_000


def test_downloads_seguidos_geram_um_evento(entrar):
    redacao = _redacao_em_pdf()
    cliente = entrar(redacao.aluno)
    url = reverse("redacoes:pdf", args=[redacao.pk])
    for _ in range(3):
        assert cliente.get(url).status_code == 200
    eventos = EventoAuditoria.objects.filter(tipo=TipoEvento.REDACAO_PDF_ACESSADO)
    assert eventos.count() == 1
    entrar(redacao.turma.professor).get(url)
    assert eventos.count() == 2  # outra pessoa conta à parte


def test_download_tem_limite_por_usuario(entrar, settings):
    settings.ACCOUNT_RATE_LIMITS = {**settings.ACCOUNT_RATE_LIMITS, "pdf_baixado": "2/h/user"}
    redacao = _redacao_em_pdf()
    cliente = entrar(redacao.aluno)
    url = reverse("redacoes:pdf", args=[redacao.pk])
    assert [cliente.get(url).status_code for _ in range(3)] == [200, 200, 429]


# --------------------------------------------------------- envio trocado
@pytest.mark.parametrize("rota", ["marcar", "notas"])
def test_recusa_quando_o_envio_mudou(entrar, rota):
    redacao = criar_redacao_vencida(texto="O carro azul.")
    cliente = entrar(redacao.turma.professor)
    html = cliente.get(_url("corrigir", redacao)).content.decode()
    assert f'name="versao_lida" value="{redacao.hash_conteudo}"' in html
    dados = {"tipo": tipo().pk, "trecho": "carro", "nota_c1": "200"}
    resposta = cliente.post(_url(rota, redacao), {**dados, "versao_lida": "f" * 64}, follow=True)
    assert "trocou o envio" in resposta.content.decode()
    assert not Correcao.objects.exists()
    cliente.post(_url(rota, redacao), {**dados, "versao_lida": redacao.hash_conteudo})
    assert Correcao.objects.exists()
    assert Marcador.objects.count() == (1 if rota == "marcar" else 0)


# ----------------------------------------------------------------- sanitizador
def _com_acao(acao, chave="/A"):
    documento = pdfs.novo(1)
    link = pikepdf.Dictionary(Type=pikepdf.Name.Annot, Subtype=pikepdf.Name.Link, Rect=[0, 0, 9, 9])
    link[chave] = acao(documento)
    documento.pages[0].Annots = pikepdf.Array([documento.make_indirect(link)])
    saida = io.BytesIO()
    documento.save(saida)
    return saida.getvalue()


def _simples(tipo_da_acao, **campos):
    return lambda _doc: pikepdf.Dictionary(S=pikepdf.Name("/" + tipo_da_acao), **campos)


def _em_fluxo(documento):
    fluxo = documento.make_stream(b"")
    fluxo.S = pikepdf.Name.JavaScript
    fluxo.JS = pikepdf.String("app.alert(1)")
    return fluxo


@pytest.mark.parametrize(
    ("acao", "chave"),
    [
        (_simples("Hide"), "/A"),
        (_simples("SetOCGState"), "/A"),
        (_simples("GoTo3DView"), "/A"),
        (_simples("Trans"), "/A"),
        (_simples("Inventada"), "/A"),
        (_simples("Named", N=pikepdf.Name("/Print")), "/A"),
        (_simples("URI", URI=pikepdf.String("https://x.example")), "/PA"),
        (_em_fluxo, "/A"),
    ],
)
def test_acao_que_nao_e_de_navegacao_sai(acao, chave):
    limpo = pdf.sanitizar(_com_acao(acao, chave))
    with pikepdf.open(io.BytesIO(limpo.conteudo)) as resultado:
        assert chave not in resultado.pages[0].Annots[0]


def test_virar_pagina_fica():
    limpo = pdf.sanitizar(_com_acao(_simples("Named", N=pikepdf.Name("/NextPage"))))
    with pikepdf.open(io.BytesIO(limpo.conteudo)) as resultado:
        assert str(resultado.pages[0].Annots[0].A.N) == "/NextPage"
