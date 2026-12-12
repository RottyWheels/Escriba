import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def _limpar_cache():
    """Os limites de tentativas do allauth ficam no cache; cada teste começa do zero."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def client_csrf():
    """Cliente que exige o token CSRF, para testar formulários (ADR 0016)."""
    from django.test import Client

    return Client(enforce_csrf_checks=True)


@pytest.fixture
def entrar(client):
    """Loga o usuário no `client`; professor e administrador já com o MFA ativo."""
    from .fabricas import ativar_mfa

    def _entrar(usuario, *, com_mfa=True):
        if com_mfa and usuario.perfil != "aluno":
            ativar_mfa(usuario)
        client.force_login(usuario)
        return client

    return _entrar
