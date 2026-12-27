"""Checagem e sanitização dos PDFs enviados (ADR 0017). Uso interno do módulo.

O PDF vem do navegador e não é confiável. Antes de chegar a outro usuário:

1. assinatura `%PDF-` no início e tamanho até 10 MB, conferidos aqui;
2. leitura, contagem de páginas e remoção do conteúdo ativo num processo
   separado (`_sanitizador.py`), sem Django, com ambiente vazio, sem rede e com
   tempo, CPU, memória e arquivos limitados. Se o pikepdf ou o qpdf tiverem uma
   falha explorável, ela fica presa nesse processo.

Só a versão sanitizada é guardada. O PDF não é rasterizado (decisão do Edwu).
"""

import json
import logging
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from importlib.util import find_spec
from pathlib import Path

from django.utils.translation import gettext as _

from escriba.contas.servicos import ErroDeRegra

TAMANHO_MAXIMO_PDF = 10 * 1024 * 1024  # 10 MiB
MAXIMO_DE_PAGINAS = 10
TEMPO_LIMITE = 20  # segundos de relógio para o processo inteiro
LIMITE_DE_CPU = 15  # segundos de CPU
LIMITE_DE_MEMORIA = 768 * 1024 * 1024  # espaço de endereçamento, em bytes
LIMITE_DE_ARQUIVOS_ABERTOS = 64
ASSINATURA = b"%PDF-"

logger = logging.getLogger(__name__)

# O que os scripts filhos importam: o pikepdf e as dependências dele.
_BIBLIOTECAS = ("pikepdf", "PIL", "deprecated", "wrapt", "packaging", "lxml")
# Acrescenta as pastas das bibliotecas ao fim do sys.path do filho e roda o script.
_PARTIDA = (
    "import runpy, sys\n"
    "quantas = int(sys.argv[1])\n"
    "sys.path += sys.argv[2 : 2 + quantas]\n"
    "sys.argv = sys.argv[2 + quantas :]\n"
    "runpy.run_path(sys.argv[0], run_name='__main__')\n"
)
_SCRIPT = Path(__file__).with_name("_sanitizador.py")
_DESENHADOR = Path(__file__).with_name("_desenhador.py")
# Código de saída do sanitizador -> código do erro de regra.
_ERROS = {
    2: "pdf_invalido",
    3: "pdf_com_paginas_demais",
    4: "pdf_com_senha",
    5: "pdf_grande_demais",
}


def _erro_do_sanitizador(codigo: str | None) -> ErroDeRegra:
    mensagens = {
        "pdf_invalido": _(
            "Este arquivo não é um PDF válido. Exporte o texto de novo como PDF e envie."
        ),
        "pdf_com_paginas_demais": _("O PDF passa de %(limite)s páginas.")
        % {"limite": MAXIMO_DE_PAGINAS},
        "pdf_com_senha": _("O PDF está protegido por senha. Envie uma versão sem senha."),
        "pdf_grande_demais": _(
            "O PDF fica grande demais depois de processado. Exporte o texto de novo como PDF."
        ),
    }
    if codigo is None:
        return ErroDeRegra(
            _(
                "Não conseguimos ler este PDF. Confira se ele abre no seu aparelho e não tem "
                "senha, ou exporte de novo."
            ),
            codigo="pdf_ilegivel",
        )
    return ErroDeRegra(mensagens[codigo], codigo=codigo)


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
        raise ErroDeRegra(_("O PDF passa de 10 MB. Envie um arquivo menor."), codigo="pdf_grande")
    arquivo.seek(0)
    dados = arquivo.read()
    if not dados.startswith(ASSINATURA):
        raise ErroDeRegra(
            _("Este arquivo não é um PDF válido. Exporte o texto de novo como PDF e envie."),
            codigo="pdf_invalido",
        )
    return dados


def _pastas_das_bibliotecas() -> list[str]:
    """Onde este processo achou as bibliotecas de PDF.

    O `-I` faz o filho ignorar o PYTHONPATH e tudo o que o processo do site pôs no
    `sys.path`. Onde as dependências só chegam por ali (é o caso da Vercel), o filho
    não achava o pikepdf e todo envio falhava. O filho recebe só estas pastas.
    """
    pastas = []
    for nome in _BIBLIOTECAS:
        modulo = find_spec(nome)
        if modulo is None or modulo.origin is None:
            continue
        origem = Path(modulo.origin)
        # Um pacote é `pasta/nome/__init__.py`; um módulo solto, `pasta/nome.py`.
        pasta = str(origem.parent.parent if origem.name == "__init__.py" else origem.parent)
        if pasta not in pastas:
            pastas.append(pasta)
    return pastas


def _registrar_falha(resultado: subprocess.CompletedProcess) -> None:
    """Deixa no log por que o processo filho quebrou, sem nada do conteúdo do PDF:
    o código de saída e o tipo da exceção. A mensagem só entra quando é falha de
    carga (biblioteca que falta), que acontece antes de o arquivo ser lido."""
    linhas = resultado.stderr.decode(errors="replace").strip().splitlines()
    ultima = linhas[-1] if linhas else ""
    tipo = re.match(r"[A-Za-z_][\w.]*(?:Error|Exception|Interrupt|Exit)\b", ultima)
    detalhe = tipo.group() if tipo else "sem exceção"
    if resultado.returncode == 127 or detalhe in ("ImportError", "ModuleNotFoundError"):
        detalhe = ultima[:300]
    logger.error("Processo de PDF terminou com código %s: %s", resultado.returncode, detalhe)


def _rodar(script: Path, argumentos: list[str], entrada: bytes) -> subprocess.CompletedProcess:
    """Roda um script de PDF no processo filho isolado (ver o início deste arquivo)."""
    pastas = _pastas_das_bibliotecas()
    comando = [
        sys.executable,
        "-I",
        "-B",
        "-c",
        _PARTIDA,
        str(len(pastas)),
        *pastas,
        str(script),
        *argumentos,
    ]
    try:
        resultado = subprocess.run(  # noqa: S603 (comando fixo, sem shell)
            comando,
            input=entrada,
            capture_output=True,
            timeout=TEMPO_LIMITE,
            env={},
            cwd=script.parent,
            preexec_fn=_limitar_recursos if os.name == "posix" else None,
            check=False,
        )
        return resultado
    except subprocess.TimeoutExpired:
        raise ErroDeRegra(
            _(
                "O PDF demorou demais para ser processado. Exporte um arquivo mais simples e "
                "tente de novo."
            ),
            codigo="pdf_demorado",
        ) from None


def sanitizar(dados: bytes) -> PdfSanitizado:
    """Roda o sanitizador no processo filho e devolve o PDF limpo e o número de páginas."""
    resultado = _rodar(_SCRIPT, [str(MAXIMO_DE_PAGINAS)], dados)
    if resultado.returncode != 0:
        if resultado.returncode not in _ERROS:
            _registrar_falha(resultado)
        raise _erro_do_sanitizador(_ERROS.get(resultado.returncode))
    saida = resultado.stdout
    paginas, conteudo = int.from_bytes(saida[:4], "big"), saida[4:]
    if not conteudo.startswith(ASSINATURA) or paginas < 1:
        raise ErroDeRegra(
            _(
                "Não conseguimos ler este PDF. Confira se ele abre no seu aparelho e não tem "
                "senha, ou exporte de novo."
            ),
            codigo="pdf_ilegivel",
        )
    return PdfSanitizado(conteudo=conteudo, paginas=paginas)


def desenhar(dados: bytes, areas: list[dict]) -> bytes:
    """PDF já sanitizado com as áreas desenhadas por cima (RF33), no processo filho.

    `areas`: página (a partir de 1), x, y, largura e altura entre 0 e 1 a partir do
    canto superior esquerdo da página como é exibida, cor `#rrggbb` e um rótulo curto.
    """
    entrada = json.dumps(areas).encode()
    resultado = _rodar(_DESENHADOR, [], len(entrada).to_bytes(4, "big") + entrada + dados)
    if resultado.returncode != 0 or not resultado.stdout.startswith(ASSINATURA):
        _registrar_falha(resultado)
        raise ErroDeRegra(
            _("Não foi possível gerar o PDF com as marcações."), codigo="pdf_marcado_falhou"
        )
    return resultado.stdout
