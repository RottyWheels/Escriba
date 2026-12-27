"""Checagem e sanitização dos PDFs no processo separado (ADR 0017)."""

import io
import zlib

import pikepdf
import pytest
from PIL import Image

from escriba.contas.servicos import ErroDeRegra
from escriba.redacoes import pdf
from escriba.redacoes._sanitizador import limpar_jpeg

from . import imagens, pdfs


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
    with pytest.raises(ErroDeRegra, match="Não conseguimos ler"):
        pdf.sanitizar(pdfs.simples())


def test_falha_desconhecida_do_processo_e_recusada(monkeypatch):
    """Por exemplo, o processo morto por passar do limite de memória."""

    class Resultado:
        returncode = -9
        stdout = b""
        stderr = b""

    monkeypatch.setattr(pdf.subprocess, "run", lambda *a, **k: Resultado())
    with pytest.raises(ErroDeRegra, match="Não conseguimos ler"):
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


# ------------------------------------------------------------ metadados (ADR 0067)
SEGREDO = b"Rua Tal, 123"


def _jpeg_com_metadados() -> bytes:
    dados = imagens.jpeg(tamanho=(32, 16), exif=imagens.exif_com(descricao=SEGREDO.decode()))
    xmp = b"http://ns.adobe.com/xap/1.0/\x00" + SEGREDO
    extras = b"".join(
        bytes((0xFF, marcador)) + (len(conteudo) + 2).to_bytes(2, "big") + conteudo
        for marcador, conteudo in ((0xE1, xmp), (0xFE, SEGREDO), (0xED, SEGREDO))
    )
    return dados[:2] + extras + dados[2:] + SEGREDO  # também depois do fim da imagem


def _pixels(dados: bytes) -> bytes:
    with Image.open(io.BytesIO(dados)) as imagem:
        return imagem.tobytes()


@pytest.mark.parametrize("opcoes", [{}, {"progressive": True}])
def test_limpar_jpeg_tira_os_metadados_sem_mexer_na_imagem(opcoes):
    original = imagens.jpeg(tamanho=(64, 48), exif=imagens.exif_com(), **opcoes)
    original = original[:2] + b"\xff\xfe\x00\x06nota" + original[2:]

    limpo = limpar_jpeg(original)

    for segredo in (b"Exif", b"nota", b"Rua Tal"):
        assert segredo not in limpo
    assert _pixels(limpo) == _pixels(original)


@pytest.mark.parametrize("dados", [b"nao e jpeg", b"\xff\xd8\xff\xe1\x99\x99curto"])
def test_limpar_jpeg_deixa_o_que_nao_sabe_ler(dados):
    assert limpar_jpeg(dados) is None


@pytest.mark.parametrize("comprimido", [False, True])
def test_pdf_sai_sem_exif_xmp_e_autor(comprimido):
    documento = pdfs.novo(1)
    jpeg = _jpeg_com_metadados()
    filtros = pikepdf.Name.DCTDecode
    if comprimido:
        jpeg = zlib.compress(jpeg)
        filtros = pikepdf.Array([pikepdf.Name.FlateDecode, pikepdf.Name.DCTDecode])
    imagem = documento.make_stream(
        jpeg,
        Type=pikepdf.Name.XObject,
        Subtype=pikepdf.Name.Image,
        Width=32,
        Height=16,
        ColorSpace=pikepdf.Name.DeviceRGB,
        BitsPerComponent=8,
    )
    imagem.Filter = filtros
    pagina = documento.pages[0]
    pagina.Resources.XObject = pikepdf.Dictionary(Im1=imagem)
    xmp = documento.make_stream(SEGREDO, Type=pikepdf.Name.Metadata)
    imagem.Metadata = xmp
    pagina.obj.Metadata = xmp
    pagina.obj.PieceInfo = pikepdf.Dictionary(App=pikepdf.String(SEGREDO))
    nota = pikepdf.Dictionary(
        Type=pikepdf.Name.Annot,
        Subtype=pikepdf.Name.Text,
        Rect=[0, 0, 10, 10],
        T=pikepdf.String(SEGREDO),
        Contents=pikepdf.String("comentario que fica"),
    )
    campo = pikepdf.Dictionary(
        Type=pikepdf.Name.Annot,
        Subtype=pikepdf.Name.Widget,
        Rect=[0, 0, 10, 10],
        T=pikepdf.String("nome_do_campo"),
    )
    pagina.obj.Annots = pikepdf.Array([nota, campo])
    documento.docinfo["/Author"] = SEGREDO.decode()
    saida = io.BytesIO()
    documento.save(saida)

    limpo = pdf.sanitizar(saida.getvalue()).conteudo

    with pikepdf.open(io.BytesIO(limpo)) as resultado:
        for objeto in resultado.objects:
            if isinstance(objeto, pikepdf.Stream):
                assert SEGREDO not in objeto.read_raw_bytes()
        pagina = resultado.pages[0]
        assert SEGREDO not in bytes(pagina.Resources.XObject.Im1.read_raw_bytes())
        assert "/Metadata" not in pagina.obj
        assert "/PieceInfo" not in pagina.obj
        assert "/T" not in pagina.obj.Annots[0]
        assert str(pagina.obj.Annots[0].Contents) == "comentario que fica"
        assert str(pagina.obj.Annots[1].T) == "nome_do_campo"
        assert pikepdf.PdfImage(pagina.Resources.XObject.Im1).as_pil_image().size == (32, 16)
    assert SEGREDO not in limpo
