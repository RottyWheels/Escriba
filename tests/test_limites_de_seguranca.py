"""Limites que impedem um usuário de derrubar o site (ADR 0066)."""

import io
import os
from datetime import timedelta

import pikepdf
import psycopg
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from escriba.atividades import servicos as atividades
from escriba.contas.adaptadores import AdaptadorDeConta
from escriba.contas.servicos import ErroDeRegra
from escriba.correcao import comparacao
from escriba.correcao import servicos as correcao
from escriba.denuncias import servicos as denuncias
from escriba.redacoes import pdf
from escriba.redacoes import servicos as redacoes

from . import pdfs
from .fabricas import criar_aluno, criar_atividade, criar_professor, criar_turma, encerrar_prazo


def _salvar(documento) -> bytes:
    saida = io.BytesIO()
    documento.save(saida, object_stream_mode=pikepdf.ObjectStreamMode.generate)
    return saida.getvalue()


def test_lista_de_anotacoes_compartilhada_nao_e_copiada():
    documento = pdfs.novo(1)
    nota = documento.make_indirect(
        pikepdf.Dictionary(Type=pikepdf.Name.Annot, Subtype=pikepdf.Name.Text)
    )
    anexo = documento.make_indirect(
        pikepdf.Dictionary(Type=pikepdf.Name.Annot, Subtype=pikepdf.Name.FileAttachment)
    )
    lista = documento.make_indirect(pikepdf.Array([nota, anexo]))
    documento.Root.X = pikepdf.Array(
        [documento.make_indirect(pikepdf.Dictionary(Annots=lista)) for _ in range(20)]
    )
    limpo = pdf.sanitizar(_salvar(documento))
    with pikepdf.open(io.BytesIO(limpo.conteudo)) as resultado:
        donos = list(resultado.Root.X)
        assert len({dono.Annots.objgen for dono in donos}) == 1  # continua uma lista só
        assert [str(a.Subtype) for a in donos[0].Annots] == ["/Text"]


def test_pdf_limpo_grande_demais_e_recusado(monkeypatch):
    # O teto do filho é fixo no script; aqui se confere a mensagem para o código 5.
    class Resultado:
        returncode = 5
        stdout = b""

    monkeypatch.setattr(pdf, "_rodar", lambda *a: Resultado())
    with pytest.raises(ErroDeRegra) as erro:
        pdf.sanitizar(pdfs.simples())
    assert erro.value.codigo == "pdf_grande_demais"


def test_sanitizador_recusa_saida_acima_do_teto():
    """O teto vale dentro do processo filho. O conteúdo aleatório não encolhe ao
    comprimir; a entrada passa dos 10 MB do envio, conferidos antes, em `ler_arquivo`."""
    documento = pdfs.novo(1)
    documento.Root.X = documento.make_stream(os.urandom(21 * 1024 * 1024))
    with pytest.raises(ErroDeRegra) as erro:
        pdf.sanitizar(_salvar(documento))
    assert erro.value.codigo == "pdf_grande_demais"


@pytest.mark.django_db(transaction=True)
def test_um_processo_de_pdf_por_vez(monkeypatch):
    monkeypatch.setattr(redacoes, "ESPERA_PELO_PDF", 0)
    parametros = connection.get_connection_params()
    parametros.pop("cursor_factory", None)
    parametros.pop("context", None)
    with psycopg.connect(**parametros, autocommit=True) as outra:
        outra.execute("SELECT pg_advisory_lock(%s)", [redacoes.TRAVA_DO_PDF])
        with pytest.raises(ErroDeRegra) as erro, redacoes._vez_do_pdf():
            pass
        assert erro.value.codigo == "pdf_ocupado"
        # Solta aqui: fechar a conexão não garante que a trava já caiu no servidor.
        outra.execute("SELECT pg_advisory_unlock(%s)", [redacoes.TRAVA_DO_PDF])
    with redacoes._vez_do_pdf():  # solta a outra, a vez volta
        pass


def test_comparacao_tem_teto():
    repetido = "x " * 1000
    assert comparacao.diferencas(repetido, repetido) is None
    longo = " ".join(str(n) for n in range(comparacao.MAXIMO_DE_PALAVRAS + 1))
    assert comparacao.diferencas(longo, "um") is None


def test_comparacao_nao_marca_a_palavra_so_porque_entrou_texto_depois():
    assert comparacao.diferencas("um dois", "um dois três") == [
        ("igual", "um dois "),
        ("inserido", "três"),
    ]


def test_atras_do_proxy_cada_cliente_tem_o_proprio_endereco(settings):
    """A contagem de proxies das settings de produção (conferida em test_settings)."""
    settings.ALLAUTH_TRUSTED_PROXY_COUNT = 1
    fabrica = RequestFactory()
    enderecos = ["203.0.113.5", "198.51.100.7"]
    vistos = [
        AdaptadorDeConta().get_client_ip(
            fabrica.get("/", HTTP_X_FORWARDED_FOR=endereco, REMOTE_ADDR="10.0.0.1")
        )
        for endereco in enderecos
    ]
    assert vistos == enderecos


@pytest.mark.django_db
def test_dominio_das_contas_excluidas_e_reservado():
    from django.core.exceptions import ValidationError

    with pytest.raises(ValidationError):
        AdaptadorDeConta().clean_email("Anonimo-1@ANONIMO.invalid")


def test_imagem_com_pixels_demais_e_recusada(monkeypatch):
    monkeypatch.setattr(atividades, "MAXIMO_DE_PIXELS", 100)
    saida = io.BytesIO()
    Image.new("RGB", (11, 10)).save(saida, format="PNG")
    arquivo = SimpleUploadedFile("i.png", saida.getvalue(), content_type="image/png")
    with pytest.raises(ErroDeRegra) as erro:
        atividades._sem_metadados(arquivo, "image/png")
    assert erro.value.codigo == "imagem_com_pixels_demais"


@pytest.mark.parametrize(
    ("inicio", "prazo", "codigo"),
    [
        (timedelta(0), timedelta(days=800), "prazo_distante"),
        (timedelta(days=-400), timedelta(days=7), "inicio_antigo"),
    ],
)
def test_datas_distantes_sao_recusadas(inicio, prazo, codigo):
    agora = timezone.now()

    def checar():
        atividades._checar_inicio_minimo(agora + inicio, agora)
        atividades._checar_datas(agora + inicio, agora + prazo, agora)

    with pytest.raises(ErroDeRegra) as erro:
        checar()
    assert erro.value.codigo == codigo


@pytest.mark.django_db
def test_marcadores_tem_teto(monkeypatch):
    professor = criar_professor()
    turma = criar_turma(professor)
    atividade = criar_atividade(professor, turmas=[turma])
    redacao = redacoes.enviar(criar_aluno(turma), atividade, texto="a a a a a")
    encerrar_prazo(atividade)
    redacao.refresh_from_db()
    monkeypatch.setattr(correcao, "MAXIMO_DE_MARCADORES", 2)
    tipo = correcao.tipos_de_marcador()["repeticao"]
    with pytest.raises(ErroDeRegra) as erro:
        correcao.marcar_trecho(professor, redacao, tipo=tipo, inicio=0, fim=1)
    assert erro.value.codigo == "marcadores_demais"


@pytest.mark.django_db
def test_download_do_pdf_marcado_tem_limite(settings, tmp_path, entrar):
    settings.MEDIA_ROOT = tmp_path
    settings.ACCOUNT_RATE_LIMITS = {"pdf_marcado": "2/h/user"}
    professor = criar_professor()
    turma = criar_turma(professor)
    atividade = criar_atividade(professor, turmas=[turma])
    aluno = criar_aluno(turma)
    redacao = redacoes.enviar(aluno, atividade, arquivo=SimpleUploadedFile("r.pdf", pdfs.simples()))
    encerrar_prazo(atividade)
    redacao.refresh_from_db()
    correcao.salvar_notas(professor, redacao, notas=dict.fromkeys(correcao.COMPETENCIAS, 120))
    correcao.concluir(professor, redacao)
    cliente = entrar(aluno)
    endereco = reverse("correcao:resultado_pdf", args=[redacao.pk])
    assert [cliente.get(endereco).status_code for _ in range(3)] == [200, 200, 429]


@pytest.mark.django_db
def test_envio_de_pdf_tem_limite(settings, tmp_path, entrar):
    settings.MEDIA_ROOT = tmp_path
    settings.ACCOUNT_RATE_LIMITS = {"pdf_envio": "1/h/user"}
    professor = criar_professor()
    turma = criar_turma(professor)
    atividade = criar_atividade(professor, turmas=[turma])
    cliente = entrar(criar_aluno(turma))
    endereco = reverse("redacoes:enviar", args=[atividade.pk])
    respostas = [
        cliente.post(
            endereco, {"formato": "pdf", "arquivo": SimpleUploadedFile("r.pdf", pdfs.simples(n))}
        )
        for n in (1, 2)
    ]
    assert respostas[0].status_code == 302
    assert "Muitos envios de PDF" in respostas[1].content.decode()


@pytest.mark.django_db
def test_copia_da_correcao_na_denuncia_e_cortada():
    professor = criar_professor()
    turma = criar_turma(professor)
    atividade = criar_atividade(professor, turmas=[turma])
    aluno = criar_aluno(turma)
    redacao = redacoes.enviar(aluno, atividade, texto="palavra " * 30)
    encerrar_prazo(atividade)
    redacao.refresh_from_db()
    tipo = correcao.tipos_de_marcador()["ortografia"]
    for numero in range(25):
        correcao.marcar_trecho(
            professor,
            redacao,
            tipo=tipo,
            inicio=numero * 8,
            fim=numero * 8 + 7,
            comentario="x" * 1000,
        )
    correcao.salvar_notas(professor, redacao, notas=dict.fromkeys(correcao.COMPETENCIAS, 120))
    correcao.concluir(professor, redacao)

    alvo = denuncias.alvo_da_correcao(aluno, redacao.pk)
    denuncia = denuncias.registrar(aluno, tipo="violacao", texto="Ofensa.", alvo=alvo)
    denuncia.refresh_from_db()
    assert len(denuncia.conteudo) == 20_000
    assert denuncia.conteudo.endswith("[cópia cortada: o restante continua na correção]")
