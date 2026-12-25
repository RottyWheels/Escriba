"""Processo filho que sanitiza um PDF com o pikepdf (ADR 0017).

Roda isolado (`python -I -B`), sem Django e com ambiente vazio: não vê segredos
nem o banco. Lê o PDF da entrada padrão e escreve na saída padrão 4 bytes com o
número de páginas (big-endian) seguidos do PDF sanitizado. Quem chama limita o
tempo e a memória; aqui o socket é desligado antes de abrir o arquivo.

Remove o conteúdo ativo sem rasterizar (o texto continua selecionável):
JavaScript, `OpenAction`, `AA`, arquivos embutidos, XFA e toda ação que não seja
de navegação dentro do próprio documento. Também apaga os metadados, que podem trazer o
nome de quem fez o arquivo e o local de uma foto (ADR 0067): os do documento, os
de cada objeto, o autor das anotações e o EXIF, o XMP e os comentários das
imagens JPEG, sem recomprimir a imagem.

Códigos de saída: 0 ok; 2 não é PDF ou está corrompido; 3 páginas demais;
4 protegido por senha; 5 o PDF limpo passa do tamanho máximo.
"""

import re
import socket
import sys

OK, NAO_E_PDF, PAGINAS_DEMAIS, COM_SENHA, SAIDA_GRANDE = 0, 2, 3, 4, 5
# Teto do PDF limpo (ADR 0066): o dobro do maior arquivo aceito.
MAXIMO_DE_SAIDA = 20 * 1024 * 1024

# Só as ações que andam dentro do próprio documento ficam (ADR 0069). Uma lista do que é
# proibido deixava passar tipos esquecidos.
ACOES_PERMITIDAS = {"/GoTo", "/Named"}
# Uma ação `Named` pode pedir qualquer item de menu do leitor; só as de virar página ficam.
NOMEADAS_PERMITIDAS = {"/NextPage", "/PrevPage", "/FirstPage", "/LastPage"}
# Chaves que guardam ações automáticas, código ou arquivos embutidos.
CHAVES_PROIBIDAS = {"/OpenAction", "/AA", "/JS", "/EF", "/XFA", "/RichMediaContent", "/URI"}
# Metadados presos a páginas, imagens e outros objetos (ADR 0067).
CHAVES_PRIVADAS = {"/Metadata", "/PieceInfo", "/LastModified"}
# Anotações em que `/T` é o nome de quem anotou. Em um campo de formulário (Widget),
# `/T` é o nome do campo e fica.
ANOTACOES_COM_AUTOR = {
    "/Text",
    "/FreeText",
    "/Line",
    "/Square",
    "/Circle",
    "/Polygon",
    "/PolyLine",
    "/Highlight",
    "/Underline",
    "/Squiggly",
    "/StrikeOut",
    "/Stamp",
    "/Caret",
    "/Ink",
    "/Redact",
}
# Em um JPEG, o primeiro marcador depois dos dados comprimidos: `FF` seguido de algo que
# não é byte escapado (00), reinício (D0 a D7) nem preenchimento (FF).
_FIM_DA_VARREDURA = re.compile(rb"\xff(?=[^\x00\xd0-\xd7\xff])")
# Chaves que apontam para uma ação, que sai se for proibida.
CHAVES_DE_ACAO = ("/A", "/Next", "/PA")
# Anotações que carregam arquivo, som, vídeo ou conteúdo rico.
ANOTACOES_PROIBIDAS = {"/FileAttachment", "/Sound", "/Movie", "/Screen", "/RichMedia", "/3D"}


def _sem_rede(*_args, **_kwargs):
    raise OSError("rede desligada na sanitização")


def _acao_proibida(pikepdf, valor, vistos: dict) -> bool:
    if isinstance(valor, pikepdf.Array):
        # A mesma lista pode ser apontada por milhares de objetos: olha uma vez só.
        chave = valor.objgen if valor.is_indirect else None
        if chave in vistos:
            return vistos[chave]
        if chave is not None:
            vistos[chave] = False  # lista que aponta para si mesma não volta a ser aberta
        proibida = any(_acao_proibida(pikepdf, item, vistos) for item in valor)
        if chave is not None:
            vistos[chave] = proibida
        return proibida
    if isinstance(valor, (pikepdf.Dictionary, pikepdf.Stream)):
        # Sem `/S` não é ação: é o item seguinte do sumário ou um atributo da estrutura.
        tipo = valor.get("/S")
        if tipo is None:
            return False
        if str(tipo) not in ACOES_PERMITIDAS:
            return True
        return str(tipo) == "/Named" and str(valor.get("/N")) not in NOMEADAS_PERMITIDAS
    return False


def _composto(pikepdf, objeto) -> bool:
    return isinstance(objeto, (pikepdf.Array, pikepdf.Dictionary, pikepdf.Stream))


def _filtrar_anotacoes(pikepdf, anotacoes, vistos: dict) -> None:
    """Tira as anotações proibidas da própria lista. Copiar a lista para cada objeto que
    aponta para ela multiplicaria o tamanho do PDF (ADR 0066)."""
    if anotacoes.is_indirect:
        chave = ("anotacoes", anotacoes.objgen)
        if chave in vistos:
            return
        vistos[chave] = True
    proibidas = [
        posicao
        for posicao, anotacao in enumerate(anotacoes)
        if isinstance(anotacao, pikepdf.Dictionary)
        and str(anotacao.get("/Subtype", "")) in ANOTACOES_PROIBIDAS
    ]
    for posicao in reversed(proibidas):
        del anotacoes[posicao]


def _segmento_que_fica(marcador: int, conteudo: bytes) -> bytes | None:
    """O conteúdo de um segmento do JPEG a manter, ou None para tirar. Saem os
    comentários e os blocos de aplicativo (EXIF, XMP, IPTC, miniaturas), menos os que
    mudam as cores da imagem: JFIF, perfil ICC e Adobe."""
    if marcador == 0xFE:
        return None
    if not 0xE0 <= marcador <= 0xEF:
        return conteudo
    if marcador == 0xE0 and conteudo.startswith(b"JFIF\x00") and len(conteudo) >= 14:
        return conteudo[:12] + b"\x00\x00"  # sem a miniatura
    if marcador == 0xE2 and conteudo.startswith(b"ICC_PROFILE\x00"):
        return conteudo
    if marcador == 0xEE and conteudo.startswith(b"Adobe"):
        return conteudo
    return None


def limpar_jpeg(dados: bytes) -> bytes | None:
    """O mesmo JPEG sem os metadados e sem o que houver depois do fim da imagem. Os dados
    comprimidos são copiados como estão. None se não der para ler a estrutura."""
    if not dados.startswith(b"\xff\xd8"):
        return None
    saida, posicao, tamanho_total = bytearray(b"\xff\xd8"), 2, len(dados)
    while True:
        # Como a libjpeg, pula bytes soltos e o preenchimento antes de um marcador.
        posicao = dados.find(b"\xff", posicao)
        if posicao < 0:
            break
        while posicao < tamanho_total and dados[posicao] == 0xFF:
            posicao += 1
        if posicao >= tamanho_total:
            break
        marcador = dados[posicao]
        posicao += 1
        if marcador == 0xD9:  # fim da imagem
            break
        if marcador <= 0x01 or 0xD0 <= marcador <= 0xD8:  # sem conteúdo
            continue
        tamanho = int.from_bytes(dados[posicao : posicao + 2], "big")
        if tamanho < 2 or posicao + tamanho > tamanho_total:
            return None
        conteudo = _segmento_que_fica(marcador, dados[posicao + 2 : posicao + tamanho])
        posicao += tamanho
        if conteudo is not None:
            saida += bytes((0xFF, marcador)) + (len(conteudo) + 2).to_bytes(2, "big") + conteudo
        if marcador == 0xDA:  # depois do cabeçalho vêm os dados comprimidos
            fim = _FIM_DA_VARREDURA.search(dados, posicao)
            saida += dados[posicao : fim.start() if fim else tamanho_total]
            posicao = fim.start() if fim else tamanho_total
    saida += b"\xff\xd9"
    return bytes(saida)


def _limpar_imagem_jpeg(pikepdf, pdf, imagem) -> None:
    """Limpa o JPEG guardado num fluxo do PDF, inclusive atrás de outros filtros."""
    filtro = imagem.get("/Filter")
    filtros = list(filtro) if isinstance(filtro, pikepdf.Array) else [filtro]
    if not filtros or str(filtros[-1]) != "/DCTDecode":
        return
    parametros = imagem.get("/DecodeParms")
    parametros = list(parametros) if isinstance(parametros, pikepdf.Array) else [parametros]
    try:
        dados = imagem.read_raw_bytes()
        if len(filtros) > 1:  # desfaz o que vem antes do JPEG num fluxo provisório
            provisorio = pikepdf.Stream(pdf, dados)
            provisorio.Filter = pikepdf.Array(filtros[:-1])
            if parametros[:-1] and any(p is not None for p in parametros[:-1]):
                provisorio.DecodeParms = pikepdf.Array(parametros[:-1])
            dados = provisorio.read_bytes()
    except (pikepdf.PdfError, pikepdf.DataDecodingError):
        return  # fluxo que não se lê também não se mostra
    limpo = limpar_jpeg(dados)
    if limpo is None:
        return
    ultimo = parametros[-1] if len(parametros) == len(filtros) else None
    imagem.write(limpo, filter=pikepdf.Name.DCTDecode, decode_parms=ultimo)


def _limpar(pikepdf, objeto, vistos: dict) -> None:
    """Percorre o objeto e os filhos diretos; os indiretos vêm de `pdf.objects`."""
    if isinstance(objeto, pikepdf.Array):
        for item in objeto:
            if _composto(pikepdf, item) and not item.is_indirect:
                _limpar(pikepdf, item, vistos)
        return
    if not isinstance(objeto, (pikepdf.Dictionary, pikepdf.Stream)):
        return
    for chave in list(objeto.keys()):
        if (
            chave in CHAVES_PROIBIDAS
            or chave in CHAVES_PRIVADAS
            or (chave in CHAVES_DE_ACAO and _acao_proibida(pikepdf, objeto[chave], vistos))
        ):
            del objeto[chave]
    if "/T" in objeto and str(objeto.get("/Subtype", "")) in ANOTACOES_COM_AUTOR:
        del objeto["/T"]
    if "/Annots" in objeto and isinstance(objeto["/Annots"], pikepdf.Array):
        _filtrar_anotacoes(pikepdf, objeto["/Annots"], vistos)
    for chave in list(objeto.keys()):
        filho = objeto[chave]
        if _composto(pikepdf, filho) and not filho.is_indirect:
            _limpar(pikepdf, filho, vistos)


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
        vistos: dict = {}
        # A lista é copiada: limpar uma imagem pode criar um objeto provisório.
        for objeto in list(pdf.objects):
            _limpar(pikepdf, objeto, vistos)
            if isinstance(objeto, pikepdf.Stream):
                _limpar_imagem_jpeg(pikepdf, pdf, objeto)
        _limpar(pikepdf, raiz, vistos)
        saida = io.BytesIO()
        # Sem /Info nem XMP: os metadados não vão junto (minimização da LGPD).
        if "/Info" in pdf.trailer:
            del pdf.trailer["/Info"]
        pdf.save(saida, encryption=False, fix_metadata_version=False)
        if saida.tell() > MAXIMO_DE_SAIDA:
            raise SystemExit(SAIDA_GRANDE)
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
