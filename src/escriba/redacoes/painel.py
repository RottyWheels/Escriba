"""O que o painel inicial mostra das redações (ADR 0059). Registrado no nucleo para
contas não depender deste módulo."""

from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from escriba.atividades import servicos as atividades
from escriba.contas import servicos as contas
from escriba.nucleo.servicos import registrar_painel

from . import servicos
from .models import Redacao, Status
from .views import _item_da_atividade, _versoes_por_atividade

# Quantas redações a corrigir o painel lista; o resto fica em "Redações recebidas".
MAXIMO_NA_LISTA = 20
# Atividade "encerrando": o prazo termina nos próximos dias.
JANELA_ENCERRANDO = timedelta(days=7)


def _para_corrigir(user, agora) -> list[Redacao]:
    """Redações que o professor já pode corrigir: prazo do aluno encerrado (RN10) ou
    reescrita (ADR 0051), e correção não concluída. As mais antigas primeiro."""
    candidatas = (
        Redacao.objects.visiveis_para(user)
        .filter(status__in=[Status.AGUARDANDO, Status.EM_CORRECAO])
        .filter(Q(versao__gt=1) | Q(atividade__prazo_em__lte=agora))
        .select_related("aluno", "atividade", "turma")
        .order_by("enviado_em", "pk")
    )
    estendidos = set(atividades.prazos_estendidos_depois_de(agora))
    return [r for r in candidatas if r.versao > 1 or (r.aluno_id, r.atividade_id) not in estendidos]


def _entregas(user, turmas, alunos_por_turma, agora) -> dict[int, dict]:
    """Por turma: quantos alunos enviaram a atividade iniciada de prazo mais recente."""
    iniciadas = atividades.atividades_visiveis_para(user).filter(inicio_em__lte=agora)
    entregas = {}
    for turma in turmas:
        atividade = iniciadas.filter(turmas=turma).order_by("-prazo_em", "-pk").first()
        if atividade is None:
            continue
        alunos = alunos_por_turma[turma.pk]
        enviaram = Redacao.objects.filter(
            atividade=atividade, turma=turma, versao=1, aluno_id__in=alunos
        ).count()
        entregas[turma.pk] = {
            "tema": atividade.tema,
            "enviaram": enviaram,
            "total": len(alunos),
            "percentual": round(100 * enviaram / len(alunos), 1) if alunos else 0,
        }
    return entregas


def _encerrando(user, alunos_por_turma, agora) -> list[dict]:
    proximas = (
        atividades.atividades_visiveis_para(user)
        .filter(inicio_em__lte=agora, prazo_em__gt=agora, prazo_em__lte=agora + JANELA_ENCERRANDO)
        .prefetch_related("turmas")
        .order_by("prazo_em", "pk")
    )
    itens = []
    for atividade in proximas:
        turmas = [t for t in atividade.turmas.all() if t.pk in alunos_por_turma]
        if not turmas:
            continue
        alunos = set().union(*(alunos_por_turma[t.pk] for t in turmas))
        enviaram = set(
            Redacao.objects.filter(atividade=atividade, versao=1, aluno_id__in=alunos).values_list(
                "aluno_id", flat=True
            )
        )
        itens.append(
            {
                "atividade": atividade,
                "turmas": ", ".join(sorted(t.nome for t in turmas)),
                "faltam": len(alunos - enviaram),
            }
        )
    return itens


@registrar_painel("professor")
def painel_do_professor(user) -> dict:
    agora = timezone.now()
    turmas = list(contas.turmas_ativas_do_professor(user))
    alunos_por_turma = {
        t.pk: set(contas.alunos_do_professor(user, [t]).values_list("pk", flat=True))
        for t in turmas
    }
    pendentes = _para_corrigir(user, agora)
    lista = pendentes[:MAXIMO_NA_LISTA]
    return {
        "para_corrigir": lista,
        "total_para_corrigir": len(pendentes),
        "turmas_na_lista": sorted({r.turma for r in lista}, key=lambda t: (t.nome, t.pk)),
        "encerrando": _encerrando(user, alunos_por_turma, agora),
        "entregas": _entregas(user, turmas, alunos_por_turma, agora),
    }


@registrar_painel("aluno")
def painel_do_aluno(user) -> dict:
    agora = timezone.now()
    visiveis = list(atividades.atividades_visiveis_para(user))
    versoes = _versoes_por_atividade(user, [a.pk for a in visiveis])
    prazos = atividades.prazos_do_aluno(user.pk, visiveis)
    para_fazer = sorted(
        (
            item
            for a in visiveis
            if (item := _item_da_atividade(user, a, versoes.get(a.pk, []), agora, prazos[a.pk]))
            and item["redacao"] is None
            and item["pode_enviar"]
        ),
        key=lambda i: (i["prazo"], i["atividade"].pk),
    )
    for item in para_fazer:
        item["rascunho"] = servicos.rascunho_pendente(user, item["atividade"], None)
    minhas = list(
        Redacao.objects.visiveis_para(user)
        .select_related("atividade")
        .order_by("-enviado_em", "-pk")
    )
    proxima = para_fazer[0] if para_fazer else None
    if proxima:
        hoje = timezone.localdate(agora)
        proxima["dias"] = (timezone.localdate(proxima["prazo"]) - hoje).days
    return {
        "proxima": proxima,
        "para_fazer": para_fazer,
        "em_correcao": [r for r in minhas if r.status != Status.CONCLUIDA],
        "corrigidas": [r for r in minhas if r.status == Status.CONCLUIDA],
    }
