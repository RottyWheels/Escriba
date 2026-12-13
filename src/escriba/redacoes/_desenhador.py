"""Processo filho que desenha as áreas marcadas sobre o PDF (RF33).

Roda isolado como o `_sanitizador.py`: sem Django, ambiente vazio, socket
desligado e recursos limitados por quem chama. Entrada padrão: 4 bytes com o
tamanho do JSON das áreas, o JSON e o PDF (já sanitizado no envio). Saída: o
PDF com um retângulo e um rótulo por área, sem rasterizar.

As áreas vêm em coordenadas da página como o PDF.js a exibe: entre 0 e 1, com
a origem no canto superior esquerdo, já considerando a rotação (`/Rotate`) e a
`CropBox`.
"""

import io
import json
import socket
import sys

OK, ERRO = 0, 2
FONTE = "/EscribaRotulo"


def _sem_rede(*_args, **_kwargs):
    raise OSError("rede desligada no desenho")


def para_pdf(caixa, rotacao: int, x: float, y: float, largura: float, altura: float):
    """Retângulo exibido (0 a 1, origem em cima à esquerda) para o espaço do PDF.

    Devolve (x0, y0, x1, y1) com x0 < x1 e y0 < y1.
    """
    x0, y0, x1, y1 = (float(v) for v in caixa)
    w, h = x1 - x0, y1 - y0

    def ponto(u: float, v: float) -> tuple[float, float]:
        if rotacao == 90:
            return x0 + v * w, y0 + u * h
        if rotacao == 180:
            return x1 - u * w, y0 + v * h
        if rotacao == 270:
            return x1 - v * w, y1 - u * h
        return x0 + u * w, y1 - v * h

    (ax, ay), (bx, by) = ponto(x, y), ponto(x + largura, y + altura)
    return min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)


def _cor(hexa: str) -> str:
    r, g, b = (int(hexa[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return f"{r:.3f} {g:.3f} {b:.3f}"


def _texto_pdf(rotulo: str) -> str:
    seguro = "".join(c for c in rotulo if c.isascii() and c.isprintable())
    return seguro.replace("\\", "").replace("(", "").replace(")", "")[:12]


def comandos(caixa, rotacao: int, areas: list[dict]) -> bytes:
    """Operadores de desenho das áreas de uma página."""
    linhas = []
    for area in areas:
        x0, y0, x1, y1 = para_pdf(
            caixa, rotacao, area["x"], area["y"], area["largura"], area["altura"]
        )
        cor = _cor(area["cor"])
        rotulo = _texto_pdf(area["rotulo"])
        linhas += [
            "q",
            f"{cor} RG 2 w",
            f"{x0:.2f} {y0:.2f} {x1 - x0:.2f} {y1 - y0:.2f} re S",
            f"{cor} rg",
            f"{x0:.2f} {y1:.2f} {6 * len(rotulo) + 6:.2f} 12 re f",
            f"BT 1 1 1 rg {FONTE} 9 Tf {x0 + 3:.2f} {y1 + 3:.2f} Td ({rotulo}) Tj ET",
            "Q",
        ]
    return ("\n".join(linhas) + "\n").encode("ascii")


def desenhar(dados: bytes, areas: list[dict]) -> bytes:
    import pikepdf

    with pikepdf.open(io.BytesIO(dados)) as pdf:
        fonte = pdf.make_indirect(
            pikepdf.Dictionary(
                Type=pikepdf.Name.Font,
                Subtype=pikepdf.Name.Type1,
                BaseFont=pikepdf.Name.Helvetica,
            )
        )
        for numero, pagina in enumerate(pdf.pages, 1):
            da_pagina = [a for a in areas if a["pagina"] == numero]
            if not da_pagina:
                continue
            recursos = pagina.obj.get("/Resources", pikepdf.Dictionary())
            pagina.obj.Resources = recursos
            if "/Font" not in recursos:
                recursos.Font = pikepdf.Dictionary()
            recursos.Font[FONTE] = fonte
            rotacao = int(pagina.obj.get("/Rotate", 0)) % 360
            caixa = pagina.cropbox
            pagina.contents_add(pdf.make_stream(b"q\n"), prepend=True)
            pagina.contents_add(
                pdf.make_stream(b"Q\n" + comandos(caixa, rotacao, da_pagina)), prepend=False
            )
        saida = io.BytesIO()
        pdf.save(saida)
        return saida.getvalue()


def main() -> int:
    socket.socket = _sem_rede  # type: ignore[misc,assignment]
    socket.create_connection = _sem_rede  # type: ignore[assignment]
    entrada = sys.stdin.buffer.read()
    tamanho = int.from_bytes(entrada[:4], "big")
    areas = json.loads(entrada[4 : 4 + tamanho])
    try:
        resultado = desenhar(entrada[4 + tamanho :], areas)
    except Exception:
        return ERRO
    sys.stdout.buffer.write(resultado)
    sys.stdout.buffer.flush()
    return OK


if __name__ == "__main__":
    sys.exit(main())
