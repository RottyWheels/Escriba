"""PDFs de teste gerados na hora com o pikepdf, inclusive os maliciosos (ADR 0016).

Nenhum PDF de verdade fica no repositório: cada teste monta o que precisa.
"""

import io

import pikepdf
from django.core.files.uploadedfile import SimpleUploadedFile

TEXTO_DA_PAGINA = b"BT /F1 12 Tf 72 720 Td (Minha redacao) Tj ET"


def _salvar(pdf: pikepdf.Pdf, **opcoes) -> bytes:
    saida = io.BytesIO()
    pdf.save(saida, **opcoes)
    return saida.getvalue()


def novo(paginas: int = 1) -> pikepdf.Pdf:
    """PDF com texto selecionável em cada página."""
    pdf = pikepdf.new()
    fonte = pdf.make_indirect(
        pikepdf.Dictionary(
            Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1, BaseFont=pikepdf.Name.Helvetica
        )
    )
    for _ in range(paginas):
        pagina = pdf.add_blank_page()
        pagina.Resources = pikepdf.Dictionary(Font=pikepdf.Dictionary(F1=fonte))
        pagina.Contents = pdf.make_stream(TEXTO_DA_PAGINA)
    return pdf


def simples(paginas: int = 1) -> bytes:
    return _salvar(novo(paginas))


def _acao(tipo: str, **campos) -> pikepdf.Dictionary:
    return pikepdf.Dictionary(S=pikepdf.Name("/" + tipo), **campos)


def malicioso() -> bytes:
    """Um pouco de tudo o que a sanitização remove (ADR 0017)."""
    pdf = novo(2)
    raiz = pdf.Root
    js = pdf.make_indirect(_acao("JavaScript", JS=pikepdf.String("app.alert('oi')")))
    raiz.OpenAction = js
    raiz.AA = pikepdf.Dictionary(WC=_acao("JavaScript", JS=pikepdf.String("fechar()")))
    anexo = pdf.make_stream(b"conteudo do anexo secreto")
    anexo.Type = pikepdf.Name.EmbeddedFile
    especificacao = pdf.make_indirect(
        pikepdf.Dictionary(
            Type=pikepdf.Name.Filespec,
            F=pikepdf.String("anexo.exe"),
            EF=pikepdf.Dictionary(F=anexo),
        )
    )
    raiz.Names = pikepdf.Dictionary(
        JavaScript=pikepdf.Dictionary(Names=pikepdf.Array([pikepdf.String("js"), js])),
        EmbeddedFiles=pikepdf.Dictionary(
            Names=pikepdf.Array([pikepdf.String("anexo.exe"), especificacao])
        ),
    )
    raiz.AcroForm = pikepdf.Dictionary(
        Fields=pikepdf.Array(), XFA=pdf.make_stream(b"<xdp:xdp>formulario</xdp:xdp>")
    )
    link = pikepdf.Dictionary(
        Type=pikepdf.Name.Annot,
        Subtype=pikepdf.Name.Link,
        Rect=[0, 0, 100, 100],
        A=_acao("URI", URI=pikepdf.String("https://malicioso.example/roubar")),
    )
    lancar = pikepdf.Dictionary(
        Type=pikepdf.Name.Annot,
        Subtype=pikepdf.Name.Link,
        Rect=[0, 100, 100, 200],
        A=_acao("Launch", F=pikepdf.String("calc.exe")),
        Next=_acao("SubmitForm", F=pikepdf.String("https://malicioso.example/form")),
    )
    importar = pikepdf.Dictionary(
        Type=pikepdf.Name.Annot,
        Subtype=pikepdf.Name.Link,
        Rect=[0, 200, 100, 300],
        A=_acao("ImportData", F=pikepdf.String("dados.fdf")),
    )
    clipe = pikepdf.Dictionary(
        Type=pikepdf.Name.Annot,
        Subtype=pikepdf.Name.FileAttachment,
        Rect=[0, 300, 100, 400],
        FS=especificacao,
    )
    pdf.pages[0].Annots = pdf.make_indirect(
        pikepdf.Array([pdf.make_indirect(a) for a in (link, lancar, importar, clipe)])
    )
    pdf.pages[1].AA = pikepdf.Dictionary(O=_acao("JavaScript", JS=pikepdf.String("abrir()")))
    pdf.docinfo["/Author"] = "Nome do Aluno"
    return _salvar(pdf)


def com_senha() -> bytes:
    return _salvar(novo(), encryption=pikepdf.Encryption(user="segredo", owner="segredo"))


def arquivo(dados: bytes, nome: str = "redacao.pdf") -> SimpleUploadedFile:
    return SimpleUploadedFile(nome, dados, content_type="application/pdf")


def proibicoes(dados: bytes) -> list[str]:
    """O que ainda sobrou de conteúdo ativo no PDF (vazio quando está limpo)."""
    achados = []
    with pikepdf.open(io.BytesIO(dados)) as pdf:
        for objeto in [pdf.Root, pdf.trailer, *pdf.objects]:
            achados += _procurar(objeto)
        if "/Author" in pdf.docinfo:
            achados.append("/Author")
    return achados


_CHAVES = {"/OpenAction", "/AA", "/JS", "/EF", "/XFA", "/EmbeddedFiles", "/JavaScript", "/URI"}
_ACOES = {"/JavaScript", "/Launch", "/SubmitForm", "/ImportData", "/URI"}


def _procurar(objeto, profundidade: int = 0) -> list[str]:
    if profundidade > 20:
        return []
    achados = []
    if isinstance(objeto, (pikepdf.Dictionary, pikepdf.Stream)):
        for chave in objeto.keys():  # noqa: SIM118 (pikepdf não itera direto)
            if chave in _CHAVES:
                achados.append(chave)
            if chave == "/S" and str(objeto[chave]) in _ACOES:
                achados.append(str(objeto[chave]))
            if chave == "/Subtype" and str(objeto[chave]) == "/FileAttachment":
                achados.append("/FileAttachment")
            filho = objeto[chave]
            if chave not in ("/Parent", "/P") and isinstance(
                filho, (pikepdf.Dictionary, pikepdf.Array, pikepdf.Stream)
            ):
                achados += _procurar(filho, profundidade + 1)
    elif isinstance(objeto, pikepdf.Array):
        for item in objeto:
            achados += _procurar(item, profundidade + 1)
    return achados
