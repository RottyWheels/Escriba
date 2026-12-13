"""Baixa o PDF.js (pdfjs-dist) fixado e conferido, sem Node.js (ADR 0013 e 0017).

Uso:
    uv run python scripts/pdfjs.py   # baixa e extrai (também usado no Dockerfile)

O pacote vem do registro do npm, na versão fixada, e é conferido pelo hash
SHA-512 publicado no campo `integrity` do registro. Só os arquivos que o
Escriba serve são extraídos para <PDFJS_CACHE>/static/vendor/pdfjs/:

- build/pdf.min.mjs e build/pdf.worker.min.mjs (a biblioteca e o worker);
- standard_fonts/ (as 14 fontes padrão que PDFs gerados por editores não embutem);
- wasm/ (decodificadores JPEG 2000 e JBIG2 de PDFs escaneados, com o fallback em
  JavaScript), sem o QuickJS: os scripts do PDF ficam desligados;
- LICENSE.

O settings põe essa pasta em STATICFILES_DIRS quando ela existe. No Docker, ela
vem de PDFJS_CACHE, fora da pasta montada. Para atualizar, troque VERSAO e
INTEGRIDADE (https://registry.npmjs.org/pdfjs-dist/<versão>, campo dist.integrity).
"""

from __future__ import annotations

import base64
import hashlib
import io
import os
import sys
import tarfile
import urllib.request
from pathlib import Path

VERSAO = "6.5.438"
INTEGRIDADE = (
    "sha512-"
    "vg8Pw1x+AFKy4AMDvhuWl5cOYV8d698UoEANoFFhc79hqXDnZQqnOXoxw3HG907WHOg1JYOvLhP756boddFxpA=="
)
URL = f"https://registry.npmjs.org/pdfjs-dist/-/pdfjs-dist-{VERSAO}.tgz"

RAIZ = Path(__file__).resolve().parent.parent
CACHE = Path(os.environ.get("PDFJS_CACHE", RAIZ / ".cache" / "pdfjs"))
DESTINO = CACHE / "static" / "vendor" / "pdfjs"
MARCA = DESTINO / f".versao-{VERSAO}"


def escolher(nome: str) -> str | None:
    """Caminho de destino do arquivo do pacote, ou None se ele não é servido."""
    if not nome.startswith("package/"):
        return None
    relativo = nome.removeprefix("package/")
    if relativo in {"build/pdf.min.mjs", "build/pdf.worker.min.mjs"}:
        return relativo.removeprefix("build/")
    if relativo == "LICENSE":
        return relativo
    pasta, _, arquivo = relativo.partition("/")
    if "/" in arquivo or not arquivo:
        return None
    if pasta == "standard_fonts" or (pasta == "wasm" and "quickjs" not in arquivo.lower()):
        return relativo
    return None


def conferir(conteudo: bytes) -> None:
    algoritmo, _, esperado = INTEGRIDADE.partition("-")
    obtido = base64.b64encode(hashlib.new(algoritmo, conteudo).digest()).decode()
    if obtido != esperado:
        raise SystemExit(f"Integridade não confere para pdfjs-dist {VERSAO}: {obtido}")


def extrair(conteudo: bytes) -> int:
    total = 0
    with tarfile.open(fileobj=io.BytesIO(conteudo), mode="r:gz") as pacote:
        for membro in pacote.getmembers():
            destino = escolher(membro.name) if membro.isfile() else None
            if destino is None:
                continue
            caminho = DESTINO / destino
            caminho.parent.mkdir(parents=True, exist_ok=True)
            caminho.write_bytes(pacote.extractfile(membro).read())
            total += 1
    return total


def main() -> int:
    if MARCA.exists():
        return 0
    print(f"Baixando {URL}", file=sys.stderr)
    with urllib.request.urlopen(URL, timeout=120) as resposta:
        conteudo = resposta.read()
    conferir(conteudo)
    total = extrair(conteudo)
    MARCA.write_text(VERSAO)
    print(f"PDF.js {VERSAO}: {total} arquivos em {DESTINO}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
