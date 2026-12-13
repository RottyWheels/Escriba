"""Funções de política do módulo correcao: a segunda camada de autorização (ADR 0017).

Funções puras sobre objetos já carregados. Quem corrige é o professor atual da
turma gravada na redação, pela regra de `redacoes.servicos.pode_corrigir`;
este módulo não conhece atividades (contrato do import-linter).
"""

from escriba.contas import servicos as contas
from escriba.redacoes import servicos as redacoes


def pode_corrigir(user, redacao) -> bool:
    """RS04: só o professor da turma grava nota, comentário ou marcador."""
    return redacoes.pode_corrigir(user, redacao)


def pode_editar(user, redacao) -> bool:
    """Marcadores e notas mudam enquanto a correção não está concluída (RF26: para
    ajustar a concluída, o professor reabre)."""
    return pode_corrigir(user, redacao) and redacao.status != redacoes.Status.CONCLUIDA


def pode_ver_resultado(user, redacao) -> bool:
    """RF28 e RF29: o aluno autor, só depois de concluída; o professor da turma, sempre."""
    if contas.e_aluno(user):
        return redacao.aluno_id == user.pk and redacao.status == redacoes.Status.CONCLUIDA
    return pode_corrigir(user, redacao)
