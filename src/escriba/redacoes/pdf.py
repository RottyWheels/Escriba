"""Checagem e sanitização dos PDFs enviados (ADR 0017). Uso interno do módulo.

O PDF vem do navegador e não é confiável. Antes de chegar a outro usuário:

1. assinatura `%PDF-` no início e tamanho até 10 MB, conferidos aqui;
2. leitura, contagem de páginas e remoção do conteúdo ativo num processo
   separado (`_sanitizador.py`), sem Django, com ambiente vazio, sem rede e com
   tempo, CPU, memória e arquivos limitados. Se o pikepdf ou o qpdf tiverem uma
   falha explorável, ela fica presa nesse processo.

Só a versão sanitizada é guardada. O PDF não é rasterizado (decisão do Edwu).
"""

import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from escriba.contas.servicos import ErroDeRegra

TAMANHO_MAXIMO_PDF = 10 * 1024 * 1024  # 10 MiB
MAXIMO_DE_PAGINAS = 10
TEMPO_LIMITE = 20  # segundos de relógio para o processo inteiro
LIMITE_DE_CPU = 15  # segundos de CPU
LIMITE_DE_MEMORIA = 768 * 1024 * 1024  # espaço de endereçamento, em bytes
LIMITE_DE_ARQUIVOS_ABERTOS = 64
ASSINATURA = b"%PDF-"

_SCRIPT = Path(__file__).with_name("_sanitizador.py")
_ERROS = {
    2: "O arquivo não é um PDF válido.",
    3: f"O PDF passa de {MAXIMO_DE_PAGINAS} páginas.",
    4: "O PDF está protegido por senha. Envie uma versão sem senha.",
}


@dataclass(frozen=True)
class PdfSanitizado:
    conteudo: bytes
    paginas: int


def _limitar_recursos() -> None:  # pragma: no cover (roda no processo filho)
    import resource

    resource.setrlimit(resource.RLIMIT_CPU, (LIMITE_DE_CPU, LIMITE_DE_CPU))
    resource.setrlimit(resource.RLIMIT_AS, (LIMITE_DE_MEMORIA, LIMITE_DE_MEMORIA))
    resource.setrlimit(
        resource.RLIMIT_NOFILE, (LIMITE_DE_ARQUIVOS_ABERTOS, LIMITE_DE_ARQUIVOS_ABERTOS)
    )
    # O filho não grava arquivo nenhum: a saída vai pelo pipe.
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def ler_arquivo(arquivo) -> bytes:
    """Confere tamanho e assinatura do arquivo enviado e devolve os bytes."""
    if arquivo.size > TAMANHO_MAXIMO_PDF:
        raise ErroDeRegra("O PDF passa de 10 MB. Envie um arquivo menor.")
    arquivo.seek(0)
    dados = arquivo.read()
    if not dados.startswith(ASSINATURA):
        raise ErroDeRegra("O arquivo não é um PDF válido.")
    return dados


def sanitizar(dados: bytes) -> PdfSanitizado:
    """Roda o sanitizador no processo filho e devolve o PDF limpo e o número de páginas."""
    comando = [sys.executable, "-I", "-B", str(_SCRIPT), str(MAXIMO_DE_PAGINAS)]
    try:
        resultado = subprocess.run(  # noqa: S603 (comando fixo, sem shell)
            comando,
            input=dados,
            capture_output=True,
            timeout=TEMPO_LIMITE,
            env={},
            cwd=_SCRIPT.parent,
            preexec_fn=_limitar_recursos if os.name == "posix" else None,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise ErroDeRegra(
            "O PDF demorou demais para ser processado. Tente outro arquivo."
        ) from None
    if resultado.returncode != 0:
        raise ErroDeRegra(_ERROS.get(resultado.returncode, "Não foi possível ler o PDF."))
    saida = resultado.stdout
    paginas, conteudo = int.from_bytes(saida[:4], "big"), saida[4:]
    if not conteudo.startswith(ASSINATURA) or paginas < 1:
        raise ErroDeRegra("Não foi possível ler o PDF.")
    return PdfSanitizado(conteudo=conteudo, paginas=paginas)
