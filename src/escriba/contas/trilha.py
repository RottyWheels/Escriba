"""A trilha de auditoria na tela do administrador (ADR 0048).

A auditoria guarda só ids (ADR 0007 e 0018). Os nomes são resolvidos aqui, na hora
de mostrar, e só de contas, campi e turmas: redações, correções, atividades e
denúncias aparecem pelo número, porque o administrador não vê o conteúdo delas.
"""

from datetime import datetime, time, timedelta

from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from escriba.nucleo.servicos import TipoEvento, consultar_eventos, registrar_evento

from .models import Campus, Turma, Usuario

CONTA = "contas.usuario"
CAMPUS = "contas.campus"
TURMA = "contas.turma"

TIPOS_DE_ALVO = [
    (CONTA, gettext_lazy("Conta")),
    (CAMPUS, gettext_lazy("Campus")),
    (TURMA, gettext_lazy("Turma")),
    ("atividades.atividade", gettext_lazy("Atividade")),
    ("redacoes.redacao", gettext_lazy("Redação")),
    ("correcao.correcao", gettext_lazy("Correção")),
    ("denuncias.denuncia", gettext_lazy("Denúncia")),
    ("denuncias.casodeabuso", gettext_lazy("Caso de abuso")),
]

_TURMAS_NOS_DADOS = {
    "turma_id": gettext_lazy("Turma"),
    "turma_anterior_id": gettext_lazy("Turma anterior"),
    "turma_nova_id": gettext_lazy("Turma nova"),
}


def _numero(termo: str) -> int | None:
    """O id escrito como "#12"; None se o termo não for isso."""
    resto = termo.removeprefix("#")
    if termo.startswith("#") and resto.isascii() and resto.isdigit() and len(resto) <= 18:
        return int(resto)
    return None


def _contas_por_termo(admin, termo: str) -> list[int]:
    return list(
        Usuario.objects.visiveis_para(admin)
        .filter(Q(nome__icontains=termo) | Q(email__icontains=termo) | Q(matricula__iexact=termo))
        .values_list("pk", flat=True)
    )


def _filtro_de_alvo(admin, alvo_tipo: str, termo: str) -> tuple[str, list[int] | None]:
    """ "#12" procura pelo número; um texto, pelo nome de campus ou turma quando esse é
    o tipo escolhido e, nos demais casos, pela conta."""
    if not termo:
        return alvo_tipo, None
    numero = _numero(termo)
    if numero is not None:
        return alvo_tipo, [numero]
    if alvo_tipo in (CAMPUS, TURMA):
        modelo = Campus if alvo_tipo == CAMPUS else Turma
        ids = modelo.objects.visiveis_para(admin).filter(nome__icontains=termo)
        return alvo_tipo, list(ids.values_list("pk", flat=True))
    if alvo_tipo in ("", CONTA):
        return CONTA, _contas_por_termo(admin, termo)
    return alvo_tipo, []  # os demais tipos não têm nome na auditoria: só o número


def _inicio_do_dia(dia) -> datetime:
    return timezone.make_aware(datetime.combine(dia, time.min))


def filtrar(admin, *, tipo="", de=None, ate=None, ator="", alvo_tipo="", alvo=""):
    """Os eventos que passam nos filtros da tela. `de` e `ate` são datas, inclusivas."""
    numero = _numero(ator)
    ator_ids = None
    if ator:
        ator_ids = [numero] if numero is not None else _contas_por_termo(admin, ator)
    alvo_tipo, alvo_ids = _filtro_de_alvo(admin, alvo_tipo, alvo)
    return consultar_eventos(
        tipo=tipo,
        desde=_inicio_do_dia(de) if de else None,
        antes_de=_inicio_do_dia(ate + timedelta(days=1)) if ate else None,
        ator_ids=ator_ids,
        alvo_tipo=alvo_tipo,
        alvo_ids=alvo_ids,
    )


def registrar_consulta(admin) -> None:
    """Abrir a trilha também vai para a trilha, sem os filtros usados (ADR 0048)."""
    registrar_evento(TipoEvento.AUDITORIA_CONSULTADA, ator=admin)


def registrar_consulta_de_conta(admin, conta) -> None:
    """Abrir o cadastro de uma conta vai para a trilha (ADR 0048)."""
    registrar_evento(TipoEvento.CONTA_CONSULTADA, ator=admin, alvo=conta)


def apresentar(admin, eventos) -> list[dict]:
    """As linhas da tela, com os ids de uma página trocados por nomes."""
    eventos = list(eventos)
    contas, campi, turmas = set(), set(), set()
    for evento in eventos:
        contas.add(evento["ator_id"])
        grupo = {CONTA: contas, CAMPUS: campi, TURMA: turmas}.get(evento["alvo_tipo"])
        if grupo is not None:
            grupo.add(evento["alvo_id"])
        turmas.update(evento["dados"].get(chave) for chave in _TURMAS_NOS_DADOS)
    pessoas = {
        conta.pk: conta
        for conta in Usuario.objects.visiveis_para(admin).filter(pk__in=contas - {None})
    }
    nomes = {
        CAMPUS: dict(
            Campus.objects.visiveis_para(admin)
            .filter(pk__in=campi - {None})
            .values_list("pk", "nome")
        ),
        TURMA: dict(
            Turma.objects.visiveis_para(admin)
            .filter(pk__in=turmas - {None})
            .values_list("pk", "nome")
        ),
    }
    return [_linha(evento, pessoas, nomes) for evento in eventos]


def _conta(pk: int, pessoas: dict) -> str:
    conta = pessoas.get(pk)
    # Aluno excluído sai do banco; professor excluído fica anonimizado.
    if conta is None or conta.email.endswith("@anonimo.invalid"):
        return _("Conta excluída (#%(numero)s)") % {"numero": pk}
    return f"{conta.nome} ({conta.email})"


def _nomeado(rotulo, pk: int, nomes: dict) -> str:
    valores = {"tipo": rotulo, "numero": pk, "nome": nomes.get(pk)}
    if pk in nomes:
        return _("%(tipo)s: %(nome)s (#%(numero)s)") % valores
    return _("%(tipo)s #%(numero)s (não existe mais)") % valores


def _alvo(evento: dict, pessoas: dict, nomes: dict) -> str:
    tipo, pk = evento["alvo_tipo"], evento["alvo_id"]
    if pk is None:
        return ""
    if tipo == CONTA:
        return _conta(pk, pessoas)
    rotulo = dict(TIPOS_DE_ALVO).get(tipo, tipo)
    if tipo in nomes:
        return _nomeado(rotulo, pk, nomes[tipo])
    return f"{rotulo} #{pk}"


def _detalhes(dados: dict, nomes: dict) -> list[str]:
    detalhes = [
        f"{rotulo}: {nomes[TURMA].get(dados[chave], _('não existe mais'))} (#{dados[chave]})"
        for chave, rotulo in _TURMAS_NOS_DADOS.items()
        if dados.get(chave) is not None
    ]
    if dados.get("quantidade") is not None:
        detalhes.append(_("Quantidade: %(total)s") % {"total": dados["quantidade"]})
    # Correção de dados a pedido: os dois campos são marcas 0 ou 1.
    if dados.get("nome"):
        detalhes.append(_("Nome corrigido"))
    if dados.get("matricula"):
        detalhes.append(_("Matrícula corrigida"))
    return detalhes


def _linha(evento: dict, pessoas: dict, nomes: dict) -> dict:
    ator = evento["ator_id"]
    return {
        "quando": evento["criado_em"],
        "evento": TipoEvento(evento["tipo"]).label,
        "ator": _conta(ator, pessoas) if ator is not None else "",
        "alvo": _alvo(evento, pessoas, nomes),
        "detalhes": _detalhes(evento["dados"], nomes),
    }
