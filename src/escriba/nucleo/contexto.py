"""Variáveis de template do núcleo."""

from django.conf import settings
from django.http import HttpRequest

from .servicos import contar_avisos_novos
from .tema import tema_escolhido


def avisos(request: HttpRequest) -> dict:
    """`avisos_novos`: quantos avisos a pessoa logada ainda não leu (o sininho)."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    return {"avisos_novos": contar_avisos_novos(user)}


def tema(request: HttpRequest) -> dict:
    """`tema`: a escolha de tema do navegador, ou vazio para seguir o aparelho (ADR 0062)."""
    return {"tema": tema_escolhido(request)}


def url_base(request: HttpRequest) -> dict:
    """`url_base`: endereço público do site, para links e imagens dos emails."""
    return {"url_base": settings.SITE_URL}
