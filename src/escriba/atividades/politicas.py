"""Funções de política do módulo atividades: a segunda camada de autorização (ADR 0017).

Funções puras: recebem o usuário, os objetos já carregados e o que precisar do
banco já calculado (por exemplo, se o texto está em uso), e respondem sim ou não.
Objeto fora do escopo já deu 404 antes, pelo `visiveis_para`.
"""

from escriba.contas import servicos as contas


def pode_gerenciar_atividades(user) -> bool:
    """Banco de textos e atividades: só professor aprovado (RF07, RF08 e RF34)."""
    return contas.e_professor_aprovado(user)


def e_autor(user, objeto) -> bool:
    return pode_gerenciar_atividades(user) and objeto.autor_id == user.pk


def pode_editar_atividade(user, atividade) -> bool:
    """RN13: só o autor edita. O professor atual da turma, se for outro, só lê
    (regra decidida 4 do ADR 0018)."""
    return e_autor(user, atividade)


def pode_mudar_turmas_e_inicio(atividade, agora) -> bool:
    """Turmas, tema e início mudam só antes de a atividade começar; depois, só o
    prazo (regra decidida 3) e os textos (RF09)."""
    return agora < atividade.inicio_em


def pode_editar_texto(user, texto, *, em_uso_iniciado: bool) -> bool:
    """Regra decidida 2: editável até começar uma atividade que o usa; depois, só
    duplicar."""
    return e_autor(user, texto) and not em_uso_iniciado


def pode_excluir_texto(user, texto, *, em_uso: bool) -> bool:
    """Texto que alguma atividade usa não sai do banco (o vínculo é PROTECT)."""
    return e_autor(user, texto) and not em_uso


def pode_ver_atividades_da_turma(user) -> bool:
    """RF12 a RF14 e RN04: o aluno vê as atividades só depois de aprovado na turma."""
    return contas.turmas_aprovadas_ids(user).exists()
