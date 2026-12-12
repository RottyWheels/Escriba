"""Fitness function do ADR 0016: toda view declara sua política de acesso.

Uma view nova precisa ser pública de forma explícita (@login_not_required) ou
declarar `politica_autorizacao` (nas views de classe, pelos mixins de
`redawrite.contas.mixins`). Esquecer as duas coisas quebra o CI. A matriz de
autorização (perfil x view -> código HTTP) fica em test_matriz_autorizacao.py.
"""

from django.urls import URLPattern, URLResolver, get_resolver

# Views de terceiros que entram sem passar por este teste, com o motivo.
# Chave: prefixo do módulo da view ou prefixo da rota.
EXCECOES: dict[str, str] = {
    "allauth.": (
        "django-allauth: login, cadastro e recuperação são públicos (login_not_required); "
        "as demais exigem login e testam o próprio usuário"
    ),
    "admin/": (
        "admin do Django: só administrador ativo (is_staff com CHECK de perfil), "
        "login pelo allauth com MFA (secure_admin_login)"
    ),
}


def _rotas(padroes, prefixo=""):
    for padrao in padroes:
        if isinstance(padrao, URLResolver):
            yield from _rotas(padrao.url_patterns, prefixo + str(padrao.pattern))
        elif isinstance(padrao, URLPattern):
            yield prefixo + str(padrao.pattern), padrao.callback


def _declara_politica(view) -> bool:
    publica = getattr(view, "login_required", True) is False
    classe = getattr(view, "view_class", None)
    return (
        publica or hasattr(view, "politica_autorizacao") or hasattr(classe, "politica_autorizacao")
    )


def _e_excecao(rota: str, view) -> bool:
    prefixos = tuple(EXCECOES)
    return rota.startswith(prefixos) or view.__module__.startswith(prefixos)


def test_toda_view_declara_politica():
    sem_politica = [
        f"{rota} -> {view.__module__}.{view.__qualname__}"
        for rota, view in _rotas(get_resolver().url_patterns)
        if not _declara_politica(view) and not _e_excecao(rota, view)
    ]
    assert sem_politica == [], "Views sem política de acesso declarada:\n" + "\n".join(sem_politica)


def test_view_sem_politica_e_detectada():
    def view_esquecida(request):  # pragma: no cover
        return None

    assert not _declara_politica(view_esquecida)
    assert not _e_excecao("painel/", view_esquecida)
