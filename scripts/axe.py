"""Baixa o axe-core fixado e conferido, para os testes E2E (ADR 0016).

Uso:
    uv run python scripts/axe.py   # baixa e extrai (também usado no Dockerfile e no CI)

O pacote vem do registro do npm, na versão fixada, e é conferido pelo hash
SHA-512 publicado no campo `integrity` do registro, como o PDF.js. Só o
`axe.min.js` e a licença são extraídos para <AXE_CACHE>/. O axe-core não é
servido pelo Escriba: os testes o injetam na página com `page.add_script_tag`.
Para atualizar, troque VERSAO e INTEGRIDADE
(https://registry.npmjs.org/axe-core/<versão>, campo dist.integrity).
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

VERSAO = "4.14.1"
INTEGRIDADE = (
    "sha512-"
    "FHfa+lmNjQZfJz1q8wKqIDwC6DExcHt/pkjNQb09a3NPjCKg2rhu5qb2S4r76ASyFNNtuFooJpZe37OgudVGtQ=="
)
URL = f"https://registry.npmjs.org/axe-core/-/axe-core-{VERSAO}.tgz"

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = Path(os.environ.get("AXE_CACHE", RAIZ / ".cache" / "axe"))
SCRIPT = DESTINO / "axe.min.js"
MARCA = DESTINO / f".versao-{VERSAO}"
ARQUIVOS = {"package/axe.min.js": "axe.min.js", "package/LICENSE": "LICENSE"}


def conferir(conteudo: bytes) -> None:
    algoritmo, _, esperado = INTEGRIDADE.partition("-")
    obtido = base64.b64encode(hashlib.new(algoritmo, conteudo).digest()).decode()
    if obtido != esperado:
        raise SystemExit(f"Integridade não confere para axe-core {VERSAO}: {obtido}")


def main() -> int:
    if MARCA.exists():
        return 0
    print(f"Baixando {URL}", file=sys.stderr)
    with urllib.request.urlopen(URL, timeout=120) as resposta:
        conteudo = resposta.read()
    conferir(conteudo)
    DESTINO.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(conteudo), mode="r:gz") as pacote:
        for membro in pacote.getmembers():
            if membro.isfile() and membro.name in ARQUIVOS:
                (DESTINO / ARQUIVOS[membro.name]).write_bytes(pacote.extractfile(membro).read())
    if not SCRIPT.exists():
        raise SystemExit("axe.min.js não encontrado no pacote")
    MARCA.write_text(VERSAO)
    print(f"axe-core {VERSAO} em {DESTINO}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
