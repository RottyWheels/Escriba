"""Atalho para a Vercel (ambiente de teste): reexporta a aplicação de src/escriba/config/wsgi.py.

A Vercel procura o ponto de entrada a partir da raiz do repositório e não enxerga o
layout src/. Ela carrega este arquivo com o nome `escriba.config.wsgi`, então o `escriba`
que o Python conhece neste ponto é esta pasta da raiz, e não o pacote real. Por isso o
código abaixo esquece os módulos provisórios, põe src/ na frente e carrega o arquivo real
por caminho. Esta pasta NÃO pode ter __init__.py.
"""

import importlib.util
import sys
from pathlib import Path

_raiz = Path(__file__).resolve().parents[2]
_src = _raiz / "src"
_real = _src / "escriba" / "config" / "wsgi.py"

if _real.is_file():
    sys.path.insert(0, str(_src))
for _nome in ("escriba.config", "escriba"):
    sys.modules.pop(_nome, None)

_spec = importlib.util.spec_from_file_location("_escriba_wsgi_real", _real)
_modulo = importlib.util.module_from_spec(_spec)
sys.modules["_escriba_wsgi_real"] = _modulo
_spec.loader.exec_module(_modulo)

application = _modulo.application
