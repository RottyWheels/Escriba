import pytest


@pytest.fixture
def client_csrf():
    """Cliente que exige o token CSRF, para testar formulários (ADR 0016)."""
    from django.test import Client

    return Client(enforce_csrf_checks=True)
