"""Variáveis de template do núcleo."""

from django.http import HttpRequest

from .servicos import contar_avisos_novos


def avisos(request: HttpRequest) -> dict:
    """`avisos_novos`: quantos avisos a pessoa logada ainda não leu (o sininho)."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    return {"avisos_novos": contar_avisos_novos(user)}
