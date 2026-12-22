"""Apoio às listas em páginas."""


def parametros_sem_pagina(request) -> str:
    """Os filtros da URL, para os links da paginação."""
    parametros = request.GET.copy()
    parametros.pop("page", None)
    return parametros.urlencode()
