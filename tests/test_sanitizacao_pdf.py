"""Checagem e sanitização dos PDFs no processo separado (ADR 0017)."""

import io

import pikepdf
import pytest

from escriba.contas.servicos import ErroDeRegra
from escriba.redacoes import pdf

from . import pdfs


def test_pdf_malicioso_sai_sem_conteudo_ativo():
    original = pdfs.malicioso()
    assert pdfs.proibicoes(original)  # o teste é sério: havia o que remover
    limpo = pdf.sanitizar(original)
    assert pdfs.proibicoes(limpo.conteudo) == []
    assert b"anexo secreto" not in limpo.conteudo
    assert limpo.paginas == 2


def test_texto_continua_selecionavel_sem_rasterizar():
    """Decisão do Edwu: o PDF não vira imagem."""
    limpo = pdf.sanitizar(pdfs.simples(3))
    with pikepdf.open(io.BytesIO(limpo.conteudo)) as resultado:
        assert len(resultado.pages) == 3
        conteudo = resultado.pages[0].Contents.read_bytes()
    assert b"(Minha redacao) Tj" in conteudo


def test_links_internos_e_anotacoes_comuns_ficam():
    documento = pdfs.novo(2)
    destino = pikepdf.Array([documento.pages[1].obj, pikepdf.Name.Fit])
    documento.pages[0].Annots = pikepdf.Array(
        [
            documento.make_indirect(
                pikepdf.Dictionary(
                    Type=pikepdf.Name.Annot,
                    Subtype=pikepdf.Name.Link,
                    Rect=[0, 0, 10, 10],
                    A=pikepdf.Dictionary(S=pikepdf.Name.GoTo, D=destino),
                )
            )
        ]
    )
    saida = io.BytesIO()
    documento.save(saida)
    limpo = pdf.sanitizar(saida.getvalue())
    with pikepdf.open(io.BytesIO(limpo.conteudo)) as resultado:
        assert str(resultado.pages[0].Annots[0].A.S) == "/GoTo"


@pytest.mark.parametrize(
    ("dados", "mensagem"),
    [
        (b"%PDF-1.7\nisto nao e um pdf de verdade", "não é um PDF válido"),
        (pdfs.simples(pdf.MAXIMO_DE_PAGINAS + 1), "passa de 10 páginas"),
        (pdfs.com_senha(), "protegido por senha"),
    ],
    ids=["corrompido", "paginas-demais", "com-senha"],
)
def test_pdf_recusado(dados, mensagem):
    with pytest.raises(ErroDeRegra, match=mensagem):
        pdf.sanitizar(dados)


def test_limite_de_paginas_aceita_o_maximo():
    assert pdf.sanitizar(pdfs.simples(pdf.MAXIMO_DE_PAGINAS)).paginas == pdf.MAXIMO_DE_PAGINAS


def test_processo_que_demora_e_interrompido(monkeypatch):
    monkeypatch.setattr(pdf, "TEMPO_LIMITE", 0.001)
    with pytest.raises(ErroDeRegra, match="demorou demais"):
        pdf.sanitizar(pdfs.simples())


def test_saida_estranha_do_processo_e_recusada(monkeypatch):
    class Resultado:
        returncode = 0
        stdout = b"\x00\x00\x00\x01nao e pdf"

    monkeypatch.setattr(pdf.subprocess, "run", lambda *a, **k: Resultado())
    with pytest.raises(ErroDeRegra, match="Não foi possível ler"):
        pdf.sanitizar(pdfs.simples())


def test_falha_desconhecida_do_processo_e_recusada(monkeypatch):
    """Por exemplo, o processo morto por passar do limite de memória."""

    class Resultado:
        returncode = -9
        stdout = b""

    monkeypatch.setattr(pdf.subprocess, "run", lambda *a, **k: Resultado())
    with pytest.raises(ErroDeRegra, match="Não foi possível ler"):
        pdf.sanitizar(pdfs.simples())


def test_processo_roda_isolado(monkeypatch):
    """Ambiente vazio (sem segredos), Python isolado e limites de recursos."""
    chamadas = {}

    def falso_run(comando, **opcoes):
        chamadas.update(comando=comando, **opcoes)
        raise pdf.subprocess.TimeoutExpired(comando, 1)

    monkeypatch.setattr(pdf.subprocess, "run", falso_run)
    with pytest.raises(ErroDeRegra):
        pdf.sanitizar(pdfs.simples())
    assert chamadas["env"] == {}
    assert chamadas["comando"][1:3] == ["-I", "-B"]
    assert chamadas["preexec_fn"] is pdf._limitar_recursos
    assert chamadas["timeout"] == pdf.TEMPO_LIMITE


def test_sanitizador_nao_abre_rede():
    from escriba.redacoes import _sanitizador

    with pytest.raises(OSError, match="rede desligada"):
        _sanitizador._sem_rede("malicioso.example", 80)


# ------------------------------------------------- checagem antes do processo
def test_arquivo_grande_demais_e_recusado_antes_de_ler():
    grande = pdfs.arquivo(b"%PDF-" + b"0" * pdf.TAMANHO_MAXIMO_PDF)
    with pytest.raises(ErroDeRegra, match="passa de 10 MB"):
        pdf.ler_arquivo(grande)


@pytest.mark.parametrize(
    "dados",
    [b"\x89PNG\r\n\x1a\n" + bytes(20), b"MZ executavel", b" %PDF-1.7 com espaco antes", b""],
    ids=["png", "exe", "espaco", "vazio"],
)
def test_arquivo_sem_assinatura_de_pdf_e_recusado(dados):
    with pytest.raises(ErroDeRegra, match="não é um PDF válido"):
        pdf.ler_arquivo(pdfs.arquivo(dados))


# ------------------------------------- o sanitizador chamado no próprio processo
# Os mesmos casos sem o processo filho, para o relatório de cobertura enxergar o
# código que roda lá dentro.
def test_sanitizador_por_dentro_limpa_e_conta_paginas():
    from escriba.redacoes import _sanitizador

    paginas, limpo = _sanitizador.sanitizar(pdfs.malicioso(), 10)
    assert paginas == 2
    assert pdfs.proibicoes(limpo) == []


@pytest.mark.parametrize(
    ("dados", "codigo"),
    [
        (b"%PDF-1.7 lixo", 2),
        (pdfs.simples(3), 3),
        (pdfs.com_senha(), 4),
    ],
    ids=["corrompido", "paginas-demais", "com-senha"],
)
def test_sanitizador_por_dentro_devolve_o_codigo_de_saida(dados, codigo):
    from escriba.redacoes import _sanitizador

    with pytest.raises(SystemExit) as saida:
        _sanitizador.sanitizar(dados, 2)
    assert saida.value.code == codigo
