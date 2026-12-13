"""Funções de política do módulo denuncias: a segunda camada de autorização (ADR 0017).

Funções puras sobre objetos já carregados.
"""

from escriba.contas import servicos as contas


def pode_ver_as_proprias(user) -> bool:
    """Quem tem conta ativa acompanha as denúncias que enviou; o administrador as
    acompanha pela fila."""
    return user.is_active and not contas.e_administrador(user)


def pode_tratar(user) -> bool:
    """Só o administrador lê a fila, muda o status e responde (ADR 0020)."""
    return contas.e_administrador(user)


def pode_ver(user, denuncia) -> bool:
    return pode_tratar(user) or denuncia.autor_id == user.pk
