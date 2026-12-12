"""Baixa e roda o CLI standalone do Tailwind CSS 4, sem Node.js (ADR 0013).

Uso:
    uv run python scripts/tailwind.py build   # gera o CSS minificado
    uv run python scripts/tailwind.py watch   # regera a cada mudança
    uv run python scripts/tailwind.py baixar  # só baixa o binário (usado no Dockerfile)

No Docker, a pasta do binário vem de TAILWIND_CACHE, fora da pasta montada.

O binário é baixado uma vez para .cache/tailwind/ e conferido pelo SHA-256
publicado na release. Para atualizar a versão, troque VERSAO e os hashes
(arquivo sha256sums.txt da release no GitHub).
"""

from __future__ import annotations

import hashlib
import os
import platform
import subprocess
import sys
import urllib.request
from pathlib import Path

VERSAO = "v4.3.5"
# fmt: off
SHA256 = {
    "tailwindcss-linux-x64": "e47695cee3f0d90623a91f3939b08bdee610eb5ad99340adff9d4145b284d6cc",
    "tailwindcss-linux-x64-musl": "bb050edd13f15006d872a9bb1772b908618a8df6806d30bf095cba26a09e640b",
    "tailwindcss-linux-arm64": "ffcd0d21dbd7c605dc12743ff0c0b47debc963c86b399674084c1c8f2c96ecad",
    "tailwindcss-linux-arm64-musl": "564dad3028c029b0c69042c66a7a79873ed7289b73fcb7b37973fbf79cb9a32f",
    "tailwindcss-macos-arm64": "f3f4f5d1727e2b693b8f1c9a1492b5dd87008c86ea286bee1589cb458e6235fc",
    "tailwindcss-macos-x64": "a63702686a3ed048b3135d84a73be49ea9d47f880c9b20e54b3ef60934ad8cdf",
    "tailwindcss-windows-x64.exe": "2803583268c53f4713e89943e211081fddb186c0a4a7d07b5c342c6ae853ec95",
}
# fmt: on

RAIZ = Path(__file__).resolve().parent.parent
ENTRADA = RAIZ / "src" / "redawrite" / "static_src" / "css" / "app.css"
SAIDA = RAIZ / "src" / "redawrite" / "static" / "css" / "app.css"
CACHE = Path(os.environ.get("TAILWIND_CACHE", RAIZ / ".cache" / "tailwind")) / VERSAO


def nome_do_binario() -> str:
    sistema = platform.system()
    maquina = platform.machine().lower()
    arquitetura = "arm64" if maquina in {"arm64", "aarch64"} else "x64"
    if sistema == "Windows":
        return "tailwindcss-windows-x64.exe"
    if sistema == "Darwin":
        return f"tailwindcss-macos-{arquitetura}"
    musl = "-musl" if platform.libc_ver()[0] != "glibc" else ""
    return f"tailwindcss-linux-{arquitetura}{musl}"


def binario() -> Path:
    nome = nome_do_binario()
    caminho = CACHE / nome
    if caminho.exists():
        return caminho
    url = f"https://github.com/tailwindlabs/tailwindcss/releases/download/{VERSAO}/{nome}"
    print(f"Baixando {url}", file=sys.stderr)
    with urllib.request.urlopen(url, timeout=120) as resposta:  # URL fixa, https
        conteudo = resposta.read()
    obtido = hashlib.sha256(conteudo).hexdigest()
    if obtido != SHA256[nome]:
        raise SystemExit(f"SHA-256 não confere para {nome}: {obtido}")
    CACHE.mkdir(parents=True, exist_ok=True)
    caminho.write_bytes(conteudo)
    caminho.chmod(0o755)
    return caminho


def main() -> int:
    modo = sys.argv[1] if len(sys.argv) > 1 else "build"
    if modo not in {"build", "watch", "baixar"}:
        print(__doc__, file=sys.stderr)
        return 2
    executavel = binario()
    if modo == "baixar":
        return 0
    comando = [str(executavel), "-i", str(ENTRADA), "-o", str(SAIDA)]
    if modo == "watch":
        # "always" continua vigiando sem terminal (Docker Compose). O polling pega as
        # mudanças feitas no Windows, que não geram eventos dentro do contêiner.
        comando += ["--watch=always"]
        if os.environ.get("TAILWIND_POLL"):
            comando += ["--poll"]
    else:
        comando += ["--minify"]
    return subprocess.call(comando)  # noqa: S603 (binário conferido pelo hash)


if __name__ == "__main__":
    raise SystemExit(main())
