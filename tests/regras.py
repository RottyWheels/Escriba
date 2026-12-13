"""Ajuda dos testes: confere o código estável do erro de regra (ADR 0025)."""

from contextlib import contextmanager

import pytest

from escriba.contas.servicos import ErroDeRegra


@contextmanager
def erro_de_regra(codigo: str):
    """Como `pytest.raises(ErroDeRegra)`, mas conferindo o `codigo`, que não muda com o
    idioma nem com a redação da mensagem."""
    with pytest.raises(ErroDeRegra) as info:
        yield info
    assert info.value.codigo == codigo, info.value.mensagem
