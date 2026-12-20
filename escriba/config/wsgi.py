"""Atalho para a Vercel (ambiente de teste): reexporta a aplicação de src/escriba/config/wsgi.py.

A Vercel procura o ponto de entrada a partir da raiz do repositório e não enxerga o
layout src/. Esta pasta NÃO pode ter __init__.py, para não esconder o pacote real.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from escriba.config.wsgi import application  # noqa: E402

__all__ = ["application"]
