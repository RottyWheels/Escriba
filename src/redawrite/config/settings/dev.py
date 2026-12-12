"""Desenvolvimento local. Nunca use em produção."""

import os
from pathlib import Path

import environ

# Lê o .env da raiz, se existir; variáveis já definidas no ambiente têm prioridade.
# Em produção não há .env lido pelo Django: o Docker Compose injeta as variáveis.
environ.Env.read_env(Path(__file__).resolve().parents[4] / ".env", overwrite=False)

# Valores padrão só para a máquina de desenvolvimento; o .env sobrescreve.
os.environ.setdefault("SECRET_KEY", "dev-inseguro-nao-use-em-producao")
os.environ.setdefault("DATABASE_URL", "postgres://redawrite:redawrite@localhost:5432/redawrite")

from .base import *  # noqa: E402, F403

DEBUG = env.bool("DEBUG", default=True)  # noqa: F405
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1", "[::1]"])  # noqa: F405

# Emails aparecem no terminal do runserver.
MAILERS = {"default": {"BACKEND": "django.core.mail.backends.console.EmailBackend"}}
