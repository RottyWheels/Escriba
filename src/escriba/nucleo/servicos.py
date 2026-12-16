"""Interface pública do módulo nucleo.

Outros módulos só importam daqui (contrato do import-linter no pyproject.toml).
Os modelos deste módulo são detalhe interno.
"""

from collections.abc import Callable, Iterable
from datetime import datetime, timedelta

from django.db import connection, models, transaction
from django.utils import timezone

from .models import EventoAuditoria, TipoEvento

__all__ = [
    "PRAZO_MINIMO_AUDITORIA",
    "TIPOS_DE_ACESSO",
    "TipoEvento",
    "anos_antes",
    "eventos_sobre",
    "executar_ganchos_exclusao",
    "expurgar_auditoria",
    "expurgar_auditoria_vencida",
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


def eventos_sobre(usuario_id: int, *, objetos: dict[str, list[int]] | None = None) -> list[dict]:
    """A trilha que diz respeito a uma pessoa, para o pedido de acesso aos dados (LGPD):
    o que ela fez, o que foi feito com a conta dela e com os objetos dela (`objetos`,
    por rótulo do modelo). Não traz ids de outras pessoas."""
    filtro = models.Q(ator_id=usuario_id) | models.Q(alvo_tipo="contas.usuario", alvo_id=usuario_id)
    for rotulo, ids in (objetos or {}).items():
        filtro |= models.Q(alvo_tipo=rotulo, alvo_id__in=ids)
    return [
        {
            "tipo": evento.tipo,
            "quando": evento.criado_em.isoformat(),
            "feito_por_voce": evento.ator_id == usuario_id,
        }
        for evento in EventoAuditoria.objects.filter(filtro).order_by("criado_em", "id")
    ]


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


# ------------------------------------------------------------------ retenção
# Prazo mínimo de guarda de toda a trilha: 6 meses, o do Marco Civil da Internet
# (art. 15) para os registros de acesso (ADR 0026). O gatilho do banco recusa apagar
# qualquer evento mais novo que isso (migração 0008), mesmo que o código peça.
PRAZO_MINIMO_AUDITORIA = timedelta(days=183)  # o mesmo do gatilho (migração 0008)


def anos_antes(momento: datetime, anos: int) -> datetime:
    """O mesmo dia e hora, `anos` antes (29 de fevereiro vira 28)."""
    try:
        return momento.replace(year=momento.year - anos)
    except ValueError:
        return momento.replace(year=momento.year - anos, day=28)


def expurgar_auditoria(
    *, antes_de: datetime, tipos: Iterable[str] | None = None, simular: bool = False
) -> int:
    """Apaga os eventos criados antes de `antes_de` (só dos `tipos`, se dados).

    A trilha continua imutável: o gatilho só deixa passar o DELETE com a marca
    `escriba.expurgo_auditoria` ligada nesta transação e para eventos com mais de 6
    meses. O próprio expurgo fica registrado, só com a quantidade. Com `simular`,
    só conta. Devolve quantos eventos foram (ou seriam) apagados.
    """
    if antes_de > timezone.now() - PRAZO_MINIMO_AUDITORIA:
        raise ValueError("A auditoria guarda todo evento por pelo menos 6 meses (ADR 0026).")
    eventos = EventoAuditoria.objects.filter(criado_em__lt=antes_de)
    if tipos is not None:
        eventos = eventos.filter(tipo__in=list(tipos))
    if simular:
        return eventos.count()
    with transaction.atomic(), connection.cursor() as cursor:
        # SET LOCAL dura até o fim da transação de fora; desliga logo depois do DELETE,
        # para valer só aqui mesmo quando quem chama já está numa transação.
        cursor.execute("SET LOCAL escriba.expurgo_auditoria = 'on'")
        try:
            quantidade, _por_tabela = eventos.delete()
        finally:
            cursor.execute("SET LOCAL escriba.expurgo_auditoria = 'off'")
        if quantidade:
            registrar_evento(TipoEvento.AUDITORIA_EXPURGADA, dados={"quantidade": quantidade})
    return quantidade


# Prazos de guarda da trilha (ADR 0026). Os registros de acesso (entradas e falhas de
# login e de MFA) ficam 1 ano: o dobro do mínimo do Marco Civil, para cobrir um pedido
# que chegue perto do fim dos 6 meses. Os demais eventos comprovam o que aconteceu com
# redações, notas, turmas e denúncias e ficam 5 anos, como as denúncias.
TIPOS_DE_ACESSO = (TipoEvento.LOGIN, TipoEvento.LOGIN_FALHOU, TipoEvento.MFA_FALHOU)
ANOS_REGISTROS_DE_ACESSO = 1
ANOS_DEMAIS_EVENTOS = 5


def expurgar_auditoria_vencida(*, agora: datetime | None = None, simular: bool = False) -> int:
    """Aplica os prazos de guarda da trilha; devolve quantos eventos saíram (ou sairiam)."""
    agora = agora or timezone.now()
    acesso = expurgar_auditoria(
        antes_de=anos_antes(agora, ANOS_REGISTROS_DE_ACESSO), tipos=TIPOS_DE_ACESSO, simular=simular
    )
    demais = expurgar_auditoria(
        antes_de=anos_antes(agora, ANOS_DEMAIS_EVENTOS),
        tipos=[tipo for tipo in TipoEvento.values if tipo not in TIPOS_DE_ACESSO],
        simular=simular,
    )
    return acesso + demais
