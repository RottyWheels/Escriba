"""Testes (pytest). Sempre contra PostgreSQL, nunca SQLite (ADR 0014 e 0016)."""

import os
from pathlib import Path

import environ

# Lê o .env da raiz, se existir; variáveis já definidas no ambiente têm prioridade.
# Em produção não há .env lido pelo Django: o Docker Compose injeta as variáveis.
environ.Env.read_env(Path(__file__).resolve().parents[4] / ".env", overwrite=False)

os.environ.setdefault("SECRET_KEY", "teste-inseguro-nao-use-em-producao")
os.environ.setdefault("DATABASE_URL", "postgres://redawrite:redawrite@localhost:5432/redawrite")

from .base import *  # noqa: E402, F403

DEBUG = False
ALLOWED_HOSTS = ["testserver", "localhost"]

# Hash rápido só nos testes; o Argon2 tem teste próprio.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
