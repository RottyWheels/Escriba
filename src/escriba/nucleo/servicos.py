"""Interface pública do módulo nucleo.

Outros módulos só importam daqui (contrato do import-linter no pyproject.toml).
Os modelos deste módulo são detalhe interno.
"""

from collections.abc import Callable, Iterable
from datetime import datetime, timedelta

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import connection, models, transaction
from django.template.loader import render_to_string
from django.utils import timezone

from .models import Aviso, EventoAuditoria, ExecucaoDeExpurgo, Expurgo, TipoAviso, TipoEvento

__all__ = [
    "PRAZO_AVISO_LIDO",
    "PRAZO_AVISO_QUALQUER",
    "PRAZO_MINIMO_AUDITORIA",
    "TIPOS_DE_ACESSO",
    "Expurgo",
    "TipoAviso",
    "TipoEvento",
    "anos_antes",
    "avisar",
    "avisos_do_usuario",
    "consultar_eventos",
    "consultar_indicadores",
    "consultar_painel",
    "contar_avisos_novos",
    "dados_dos_avisos",
    "eventos_sobre",
    "executar_ganchos_exclusao",
    "expurgar_auditoria",
    "expurgar_auditoria_vencida",
    "expurgar_avisos",
    "marcar_aviso_lido",
    "marcar_avisos_lidos",
    "registrar_evento",
    "registrar_expurgo",
    "registrar_gancho_exclusao",
    "registrar_indicadores",
    "registrar_painel",
    "ultimos_expurgos",
]


def _id(objeto: models.Model | int | None) -> int | None:
    if objeto is None or isinstance(objeto, int):
        return objeto
    return objeto.pk


def _ha_evento(tipo, ator, alvo: models.Model, janela: timedelta) -> bool:
    return EventoAuditoria.objects.filter(
        tipo=tipo,
        ator_id=_id(ator),
        alvo_tipo=alvo._meta.label_lower,
        alvo_id=_id(alvo),
        criado_em__gt=timezone.now() - janela,
    ).exists()


def registrar_evento(
    tipo: TipoEvento,
    *,
    ator: models.Model | int | None = None,
    alvo: models.Model | None = None,
    dados: dict[str, int | None] | None = None,
    janela: timedelta | None = None,
) -> None:
    """Grava um evento na trilha de auditoria (ADR 0007 e 0018).

    `dados` aceita só ids (inteiros ou nulo): a auditoria não guarda dados pessoais.

    Com `janela`, não repete o mesmo tipo, ator e alvo dentro dela (ADR 0069).
    """
    dados = dados or {}
    for chave, valor in dados.items():
        if valor is not None and (not isinstance(valor, int) or isinstance(valor, bool)):
            raise TypeError(f"A auditoria guarda só ids; '{chave}' não é um id.")
    if janela is not None and alvo is not None and _ha_evento(tipo, ator, alvo, janela):
        return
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


def consultar_eventos(
    *,
    tipo: str = "",
    desde: datetime | None = None,
    antes_de: datetime | None = None,
    ator_ids: Iterable[int] | None = None,
    alvo_tipo: str = "",
    alvo_ids: Iterable[int] | None = None,
) -> models.QuerySet:
    """A trilha para a tela do administrador (ADR 0048), do mais novo para o mais antigo.

    Só leitura, em dicionários. Quem chama checa a permissão. `None` em `ator_ids` ou
    `alvo_ids` não filtra; uma lista vazia não encontra nada.
    """
    eventos = EventoAuditoria.objects.all()
    if tipo:
        eventos = eventos.filter(tipo=tipo)
    if desde is not None:
        eventos = eventos.filter(criado_em__gte=desde)
    if antes_de is not None:
        eventos = eventos.filter(criado_em__lt=antes_de)
    if ator_ids is not None:
        eventos = eventos.filter(ator_id__in=list(ator_ids))
    if alvo_tipo:
        eventos = eventos.filter(alvo_tipo=alvo_tipo)
    if alvo_ids is not None:
        eventos = eventos.filter(alvo_id__in=list(alvo_ids))
    return eventos.order_by("-criado_em", "-id").values(
        "tipo", "criado_em", "ator_id", "alvo_tipo", "alvo_id", "dados"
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


# ------------------------------------------------------- painel de situação
# Os contadores de um módulo de cima (denúncias) chegam ao painel do administrador,
# que fica em contas, do mesmo jeito que os ganchos de exclusão (ADR 0048).
_INDICADORES: dict[str, Callable[[], dict[str, int]]] = {}


def registrar_indicadores(nome: str) -> Callable:
    """Decorador: registra a função que devolve os contadores de `nome`, só números."""

    def registrar(funcao: Callable[[], dict[str, int]]) -> Callable[[], dict[str, int]]:
        _INDICADORES[nome] = funcao
        return funcao

    return registrar


def consultar_indicadores(nome: str) -> dict[str, int]:
    """Os contadores registrados em `nome`. Quem chama checa a permissão."""
    return _INDICADORES[nome]()


# ------------------------------------------------------------ painel inicial
# O painel fica em contas, mas o que ele mostra vem também de módulos de cima
# (redações e correção), que se registram aqui (ADR 0059).
_PAINEIS: dict[str, Callable] = {}


def registrar_painel(nome: str) -> Callable:
    """Decorador: registra a função que recebe o usuário e devolve os dados de `nome`."""

    def registrar(funcao: Callable) -> Callable:
        _PAINEIS[nome] = funcao
        return funcao

    return registrar


def consultar_painel(nome: str, user) -> dict:
    """Os dados registrados em `nome` para `user`. A função registrada limita o que o
    usuário pode ver."""
    return _PAINEIS[nome](user)


def registrar_expurgo(expurgo: Expurgo, *, agora: datetime | None = None) -> None:
    """Marca que o expurgo rodou, mesmo sem ter apagado nada."""
    ExecucaoDeExpurgo.objects.update_or_create(
        expurgo=Expurgo(expurgo), defaults={"executado_em": agora or timezone.now()}
    )


def ultimos_expurgos() -> list[dict]:
    """A última execução de cada expurgo; `executado_em` é None para o que nunca rodou."""
    datas = dict(ExecucaoDeExpurgo.objects.values_list("expurgo", "executado_em"))
    return [{"nome": expurgo.label, "executado_em": datas.get(expurgo)} for expurgo in Expurgo]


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
    if not simular:
        registrar_expurgo(Expurgo.AUDITORIA)
    return acesso + demais


# ------------------------------------------------------------------- avisos
# Prazos de guarda dos avisos (ADR 0047): lidos saem em 30 dias, os demais em 90.
PRAZO_AVISO_LIDO = timedelta(days=30)
PRAZO_AVISO_QUALQUER = timedelta(days=90)
LIMITE_DE_AVISOS_NA_LISTA = 100


def avisar(
    usuarios: Iterable[models.Model | int],
    tipo: TipoAviso,
    texto: str,
    *,
    url: str = "",
    chave: str = "",
) -> None:
    """Cria um aviso para cada pessoa de `usuarios` (ADR 0047).

    `url` é um caminho do próprio site (começa com uma barra). Com `chave`, a pessoa
    recebe o aviso uma vez só: repetir a chamada não duplica.
    """
    if url and (not url.startswith("/") or url.startswith("//")):
        raise ValueError("O endereço do aviso é um caminho do próprio site.")
    ids = {_id(usuario) for usuario in usuarios}
    Aviso.objects.bulk_create(
        [
            Aviso(
                usuario_id=usuario_id,
                tipo=TipoAviso(tipo),
                texto=texto[:200],
                url=url,
                chave=chave,
            )
            for usuario_id in sorted(ids)
        ],
        ignore_conflicts=True,
    )


def avisos_do_usuario(usuario: models.Model | int) -> list[Aviso]:
    """Os avisos mais novos da pessoa, do mais novo para o mais antigo."""
    consulta = Aviso.objects.filter(usuario_id=_id(usuario))
    return list(consulta[:LIMITE_DE_AVISOS_NA_LISTA])


def contar_avisos_novos(usuario: models.Model | int) -> int:
    return Aviso.objects.filter(usuario_id=_id(usuario), lido_em__isnull=True).count()


def marcar_aviso_lido(usuario: models.Model | int, aviso_id: int) -> bool:
    """Marca um aviso da própria pessoa como lido. Devolve False se não é dela."""
    marcados = Aviso.objects.filter(
        usuario_id=_id(usuario), pk=aviso_id, lido_em__isnull=True
    ).update(lido_em=timezone.now())
    return bool(marcados) or Aviso.objects.filter(usuario_id=_id(usuario), pk=aviso_id).exists()


def marcar_avisos_lidos(usuario: models.Model | int) -> int:
    return Aviso.objects.filter(usuario_id=_id(usuario), lido_em__isnull=True).update(
        lido_em=timezone.now()
    )


def dados_dos_avisos(usuario_id: int) -> list[dict]:
    """Os avisos guardados da pessoa, para o pedido de acesso aos dados (LGPD)."""
    return [
        {
            "texto": aviso.texto,
            "criado_em": aviso.criado_em.isoformat(),
            "lido_em": aviso.lido_em.isoformat() if aviso.lido_em else None,
        }
        for aviso in Aviso.objects.filter(usuario_id=usuario_id).order_by("criado_em", "id")
    ]


def expurgar_avisos(*, agora: datetime | None = None, simular: bool = False) -> int:
    """Apaga os avisos lidos há mais de 30 dias e os demais com mais de 90."""
    agora = agora or timezone.now()
    vencidos = Aviso.objects.filter(
        models.Q(lido_em__lt=agora - PRAZO_AVISO_LIDO)
        | models.Q(criado_em__lt=agora - PRAZO_AVISO_QUALQUER)
    )
    if simular:
        return vencidos.count()
    quantidade = vencidos.delete()[0]
    registrar_expurgo(Expurgo.AVISOS)
    return quantidade


@registrar_gancho_exclusao
def _apagar_avisos_da_conta(usuario_id: int) -> None:
    """Gancho de exclusão (ADR 0018): os avisos saem junto com a conta."""
    Aviso.objects.filter(usuario_id=usuario_id).delete()


def enviar_email(template: str, destinatario: str, assunto: str, contexto: dict) -> None:
    """Envia um email com versão texto e HTML (templates `email/<template>.txt` e `.html`).
    O endereço do site vai em `url_base`."""
    contexto = {"url_base": settings.SITE_URL, **contexto}
    mensagem = EmailMultiAlternatives(
        assunto, render_to_string(f"email/{template}.txt", contexto), None, [destinatario]
    )
    mensagem.attach_alternative(render_to_string(f"email/{template}.html", contexto), "text/html")
    mensagem.send()
