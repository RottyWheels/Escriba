"""Fitness function do ADR 0016: toda view declara sua política de acesso.

Uma view nova precisa ser pública de forma explícita (@login_not_required) ou
declarar `politica_autorizacao`. Esquecer as duas coisas quebra o CI.
Quando a matriz de autorização (perfil x view -> código HTTP) for criada,
ela substitui este teste.
"""

from django.urls import URLPattern, URLResolver, get_resolver

# Views de terceiros que entram sem passar por este teste, com o motivo.
EXCECOES: dict[str, str] = {}


def _rotas(padroes, prefixo=""):
    for padrao in padroes:
        if isinstance(padrao, URLResolver):
            yield from _rotas(padrao.url_patterns, prefixo + str(padrao.pattern))
        elif isinstance(padrao, URLPattern):
            yield prefixo + str(padrao.pattern), padrao.callback


def _declara_politica(view) -> bool:
    publica = getattr(view, "login_required", True) is False
    return publica or hasattr(view, "politica_autorizacao")


def test_toda_view_declara_politica():
    sem_politica = [
        f"{rota} -> {view.__module__}.{view.__qualname__}"
        for rota, view in _rotas(get_resolver().url_patterns)
        if not _declara_politica(view) and f"{view.__module__}.{view.__qualname__}" not in EXCECOES
    ]
    assert sem_politica == [], "Views sem política de acesso declarada:\n" + "\n".join(sem_politica)


def test_view_sem_politica_e_detectada():
    def view_esquecida(request):  # pragma: no cover
        return None

    assert not _declara_politica(view_esquecida)
