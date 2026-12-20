"""Ponto de entrada da Vercel (ambiente de teste): a mesma aplicação WSGI do Django."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "escriba.config.settings.vercel")

from escriba.config.wsgi import application as app  # noqa: E402

__all__ = ["app"]
