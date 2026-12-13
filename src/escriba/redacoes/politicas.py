"""Funções de política do módulo redacoes: a segunda camada de autorização (ADR 0017).

Funções puras: recebem o usuário, os objetos já carregados e a hora, e
respondem sim ou não. Objeto fora do escopo já deu 404 antes, pelo
`visiveis_para`.
"""

from django.utils import timezone

from escriba.contas import servicos as contas


def pode_enviar_redacoes(user) -> bool:
    """Só o aluno aprovado numa turma envia (RN04 e ADR 0020)."""
    return contas.turma_aprovada_id(user) is not None


def atividade_aberta(atividade, agora) -> bool:
    """RN05 e RS01: o envio vale só entre o início e o prazo."""
    return atividade.inicio_em <= agora < atividade.prazo_em


def pode_enviar(user, atividade, redacao, agora) -> bool:
    """Primeiro envio ou edição (RF15, RF16 e RF31): aluno aprovado, atividade aberta e,
    se já houver redação, correção ainda não começada (RS02)."""
    return (
        pode_enviar_redacoes(user)
        and atividade_aberta(atividade, agora)
        and (redacao is None or redacao.aguardando)
    )


def pode_ver_redacoes_recebidas(user) -> bool:
    """RF19: lista das redações das turmas do professor."""
    return contas.e_professor_aprovado(user)


def e_professor_da_redacao(user, redacao) -> bool:
    """Professor atual da turma gravada na redação (regra decidida 4 do ADR 0018)."""
    return contas.e_professor_aprovado(user) and redacao.turma.professor_id == user.pk


def prazo_encerrado(redacao, agora) -> bool:
    """O prazo da atividade da redação já passou (o limite exato já conta como encerrado)."""
    return agora >= redacao.atividade.prazo_em


def pode_corrigir(user, redacao, agora=None) -> bool:
    """Exposta ao módulo correcao pelos serviços, para que ele não importe atividades.

    RN10: a correção só começa depois do prazo, para o aluno poder editar até o fim.
    A correção já começada (texto congelado) continua mesmo se o prazo for estendido.
    """
    if not e_professor_da_redacao(user, redacao):
        return False
    return not redacao.aguardando or prazo_encerrado(redacao, agora or timezone.now())
