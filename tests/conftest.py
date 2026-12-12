# O cache fica no PostgreSQL (nucleo_cache): os limites de tentativas do allauth voltam
# a zero sozinhos, porque cada teste roda numa transação desfeita no fim.
import pytest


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
