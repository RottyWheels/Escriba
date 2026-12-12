"""Interface pública do módulo nucleo.

Outros módulos só importam daqui (contrato do import-linter no pyproject.toml).
Os modelos deste módulo são detalhe interno.
"""

from collections.abc import Callable

from django.db import models

from .models import EventoAuditoria, TipoEvento

__all__ = [
    "TipoEvento",
    "executar_ganchos_exclusao",
    "registrar_evento",
    "registrar_gancho_exclusao",
]


def _id(objeto: models.Model | int | None) -> int | None:
    if objeto is None or isinstance(objeto, int):
        return objeto
    return objeto.pk


def registrar_evento(
    tipo: TipoEvento,
    *,
    ator: models.Model | int | None = None,
    alvo: models.Model | None = None,
    dados: dict[str, int | None] | None = None,
) -> None:
    """Grava um evento na trilha de auditoria (ADR 0007 e 0018).

    `dados` aceita só ids (inteiros ou nulo): a auditoria não guarda dados pessoais.
    """
    dados = dados or {}
    for chave, valor in dados.items():
        if valor is not None and (not isinstance(valor, int) or isinstance(valor, bool)):
            raise TypeError(f"A auditoria guarda só ids; '{chave}' não é um id.")
    EventoAuditoria.objects.create(
        tipo=TipoEvento(tipo),
        ator_id=_id(ator),
        alvo_tipo=alvo._meta.label_lower if alvo is not None else "",
        alvo_id=_id(alvo),
        dados=dados,
    )


# ------------------------------------------------------- ganchos de exclusão
# Um módulo de cima (redações, por exemplo) registra aqui o que apagar quando uma
# conta é excluída, sem que contas precise conhecê-lo (ADR 0018).
_GANCHOS_EXCLUSAO: list[Callable[[int], None]] = []


def registrar_gancho_exclusao(gancho: Callable[[int], None]) -> Callable[[int], None]:
    """Registra uma função chamada com o id do usuário antes de a conta ser excluída.

    Pode ser usada como decorador. Registrar a mesma função duas vezes não a duplica.
    """
    if gancho not in _GANCHOS_EXCLUSAO:
        _GANCHOS_EXCLUSAO.append(gancho)
    return gancho


def executar_ganchos_exclusao(usuario_id: int) -> None:
    """Chama os ganchos registrados, na ordem do registro, dentro da transação de quem chama."""
    for gancho in list(_GANCHOS_EXCLUSAO):
        gancho(usuario_id)
