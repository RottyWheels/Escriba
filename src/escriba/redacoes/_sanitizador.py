"""Processo filho que sanitiza um PDF com o pikepdf (ADR 0017).

Roda isolado (`python -I -B`), sem Django e com ambiente vazio: não vê segredos
nem o banco. Lê o PDF da entrada padrão e escreve na saída padrão 4 bytes com o
número de páginas (big-endian) seguidos do PDF sanitizado. Quem chama limita o
tempo e a memória; aqui o socket é desligado antes de abrir o arquivo.

Remove o conteúdo ativo sem rasterizar (o texto continua selecionável):
JavaScript, `OpenAction`, `AA`, arquivos embutidos, XFA e as ações que abrem
programas, enviam dados ou levam para fora (`Launch`, `SubmitForm`,
`ImportData`, `URI` e afins). Também apaga os metadados do documento, que
podem trazer o nome de quem fez o arquivo.

Códigos de saída: 0 ok; 2 não é PDF ou está corrompido; 3 páginas demais;
4 protegido por senha.
"""

import socket
import sys

OK, NAO_E_PDF, PAGINAS_DEMAIS, COM_SENHA = 0, 2, 3, 4

# Ações que executam código, abrem programas ou arquivos, mandam dados ou levam a
# outro endereço. As de navegação interna (GoTo, Named) ficam.
ACOES_PROIBIDAS = {
    "/JavaScript",
    "/Launch",
    "/SubmitForm",
    "/ImportData",
    "/URI",
    "/GoToR",
    "/GoToE",
    "/RichMediaExecute",
    "/ResetForm",
    "/Rendition",
    "/Sound",
    "/Movie",
}
# Chaves que guardam ações automáticas, código ou arquivos embutidos.
CHAVES_PROIBIDAS = {"/OpenAction", "/AA", "/JS", "/EF", "/XFA", "/RichMediaContent", "/URI"}
# Chaves que apontam para uma ação, que sai se for proibida.
CHAVES_DE_ACAO = ("/A", "/Next")
# Anotações que carregam arquivo, som, vídeo ou conteúdo rico.
ANOTACOES_PROIBIDAS = {"/FileAttachment", "/Sound", "/Movie", "/Screen", "/RichMedia", "/3D"}


def _sem_rede(*_args, **_kwargs):
    raise OSError("rede desligada na sanitização")


def _acao_proibida(pikepdf, valor) -> bool:
    if isinstance(valor, pikepdf.Array):
        return any(_acao_proibida(pikepdf, item) for item in valor)
    if isinstance(valor, pikepdf.Dictionary):
        tipo = valor.get("/S")
        return tipo is not None and str(tipo) in ACOES_PROIBIDAS
    return False


def _composto(pikepdf, objeto) -> bool:
    return isinstance(objeto, (pikepdf.Array, pikepdf.Dictionary, pikepdf.Stream))


def _limpar(pikepdf, objeto) -> None:
    """Percorre o objeto e os filhos diretos; os indiretos vêm de `pdf.objects`."""
    if isinstance(objeto, pikepdf.Array):
        for item in objeto:
            if _composto(pikepdf, item) and not item.is_indirect:
                _limpar(pikepdf, item)
        return
    if not isinstance(objeto, (pikepdf.Dictionary, pikepdf.Stream)):
        return
    for chave in list(objeto.keys()):
        if chave in CHAVES_PROIBIDAS or (
            chave in CHAVES_DE_ACAO and _acao_proibida(pikepdf, objeto[chave])
        ):
            del objeto[chave]
    if "/Annots" in objeto and isinstance(objeto["/Annots"], pikepdf.Array):
        anotacoes = [
            anotacao
            for anotacao in objeto["/Annots"]
            if not (
                isinstance(anotacao, pikepdf.Dictionary)
                and str(anotacao.get("/Subtype", "")) in ANOTACOES_PROIBIDAS
            )
        ]
        objeto["/Annots"] = pikepdf.Array(anotacoes)
    for chave in list(objeto.keys()):
        filho = objeto[chave]
        if _composto(pikepdf, filho) and not filho.is_indirect:
            _limpar(pikepdf, filho)


def sanitizar(dados: bytes, max_paginas: int) -> tuple[int, bytes]:
    import io

    import pikepdf

    try:
        pdf = pikepdf.open(io.BytesIO(dados))
    except pikepdf.PasswordError:
        raise SystemExit(COM_SENHA) from None
    except pikepdf.PdfError:
        raise SystemExit(NAO_E_PDF) from None
    with pdf:
        paginas = len(pdf.pages)
        if paginas == 0:
            raise SystemExit(NAO_E_PDF)
        if paginas > max_paginas:
            raise SystemExit(PAGINAS_DEMAIS)
        raiz = pdf.Root
        if "/Names" in raiz:
            for chave in ("/JavaScript", "/EmbeddedFiles"):
                if chave in raiz.Names:
                    del raiz.Names[chave]
        if "/Metadata" in raiz:
            del raiz["/Metadata"]
        for objeto in pdf.objects:
            _limpar(pikepdf, objeto)
        _limpar(pikepdf, raiz)
        saida = io.BytesIO()
        # Sem /Info nem XMP: os metadados não vão junto (minimização da LGPD).
        if "/Info" in pdf.trailer:
            del pdf.trailer["/Info"]
        pdf.save(saida, encryption=False, fix_metadata_version=False)
        return paginas, saida.getvalue()


def main() -> int:
    socket.socket = _sem_rede  # type: ignore[misc,assignment]
    socket.create_connection = _sem_rede  # type: ignore[assignment]
    max_paginas = int(sys.argv[1])
    dados = sys.stdin.buffer.read()
    paginas, pdf = sanitizar(dados, max_paginas)
    sys.stdout.buffer.write(paginas.to_bytes(4, "big"))
    sys.stdout.buffer.write(pdf)
    sys.stdout.buffer.flush()
    return OK


if __name__ == "__main__":
    sys.exit(main())
