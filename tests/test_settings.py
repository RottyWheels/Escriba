"""As settings de produção recusam configuração insegura (ADR 0019)."""

import importlib
import sys

import pytest
from django.core.exceptions import ImproperlyConfigured

MODULO = "redawrite.config.settings.prod"
CHAVE_BOA = "x" * 60


def _carregar_prod(monkeypatch, **variaveis):
    for nome in ("SECRET_KEY", "ALLOWED_HOSTS", "DATABASE_URL"):
        monkeypatch.delenv(nome, raising=False)
    for nome, valor in variaveis.items():
        monkeypatch.setenv(nome, valor)
    monkeypatch.delitem(sys.modules, MODULO, raising=False)
    monkeypatch.delitem(sys.modules, "redawrite.config.settings.base", raising=False)
    return importlib.import_module(MODULO)


def test_prod_exige_secret_key(monkeypatch):
    with pytest.raises(ImproperlyConfigured):
        _carregar_prod(monkeypatch, ALLOWED_HOSTS="a.b", DATABASE_URL="postgres://u:p@h/d")


def test_prod_recusa_secret_key_curta(monkeypatch):
    with pytest.raises(ImproperlyConfigured, match="50"):
        _carregar_prod(
            monkeypatch, SECRET_KEY="curta", ALLOWED_HOSTS="a.b", DATABASE_URL="postgres://u:p@h/d"
        )


def test_prod_exige_allowed_hosts(monkeypatch):
    with pytest.raises(ImproperlyConfigured):
        _carregar_prod(monkeypatch, SECRET_KEY=CHAVE_BOA, DATABASE_URL="postgres://u:p@h/d")


def test_prod_seguro_por_padrao(monkeypatch):
    prod = _carregar_prod(
        monkeypatch,
        SECRET_KEY=CHAVE_BOA,
        ALLOWED_HOSTS="redawrite.exemplo.com",
        DATABASE_URL="postgres://u:p@h/d",
    )
    assert prod.DEBUG is False
    assert prod.SECURE_SSL_REDIRECT is True
    assert prod.SESSION_COOKIE_SECURE is True
    assert prod.CSRF_COOKIE_SECURE is True
    assert prod.SECURE_PROXY_SSL_HEADER == ("HTTP_X_FORWARDED_PROTO", "https")
    assert prod.SECURE_HSTS_PRELOAD is False
    assert prod.DATABASES["default"]["ENGINE"] == "django.db.backends.postgresql"
