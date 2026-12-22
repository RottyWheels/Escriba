"""Funções de política do módulo redacoes: a segunda camada de autorização (ADR 0017).

Funções puras: recebem o usuário, os objetos já carregados e a hora, e
respondem sim ou não. Objeto fora do escopo já deu 404 antes, pelo
`visiveis_para`.
"""

from django.utils import timezone

from escriba.contas import servicos as contas


def pode_enviar_redacoes(user) -> bool:
    """Só o aluno aprovado numa turma envia (RN04 e ADR 0020)."""
    return contas.turmas_aprovadas_ids(user).exists()


def atividade_aberta(atividade, agora, *, prazo=None) -> bool:
    """RN05 e RS01: o envio vale só entre o início e o prazo. `prazo` é o do aluno,
    quando o professor o estendeu (ADR 0058)."""
    return atividade.inicio_em <= agora < (prazo or atividade.prazo_em)


def pode_enviar(user, atividade, redacao, agora, *, prazo=None) -> bool:
    """Primeiro envio ou edição (RF15, RF16 e RF31): aluno aprovado, atividade aberta e,
    se já houver redação, correção ainda não começada (RS02)."""
    return (
        pode_enviar_redacoes(user)
        and atividade_aberta(atividade, agora, prazo=prazo)
        and (redacao is None or redacao.aguardando)
    )


def pode_reescrever(user, base, seguinte) -> bool:
    """ADR 0051: o autor, aprovado na turma da redação e com ela não arquivada. A versão
    nova nasce de uma já corrigida e pode ser trocada até a correção dela começar. Não
    depende do prazo da atividade, que já passou quando a correção saiu."""
    if base.aluno_id != user.pk or base.turma.arquivada_em is not None:
        return False
    if not contas.turmas_aprovadas_ids(user).filter(turma_id=base.turma_id).exists():
        return False
    return base.status == "concluida" if seguinte is None else seguinte.aguardando


def pode_ver_redacoes_recebidas(user) -> bool:
    """RF19: lista das redações das turmas do professor."""
    return contas.e_professor_aprovado(user)


def e_professor_da_redacao(user, redacao) -> bool:
    """Professor atual da turma gravada na redação (regra decidida 4 do ADR 0018)."""
    return contas.e_professor_aprovado(user) and redacao.turma.professor_id == user.pk


def prazo_encerrado(redacao, agora, *, prazo=None) -> bool:
    """O prazo da redação já passou (o limite exato já conta como encerrado): o da
    atividade ou o estendido para o aluno (ADR 0058)."""
    return agora >= (prazo or redacao.atividade.prazo_em)


def pode_corrigir(user, redacao, agora=None, *, prazo=None) -> bool:
    """Exposta ao módulo correcao pelos serviços, para que ele não importe atividades.

    RN10: a correção só começa depois do prazo, para o aluno poder editar até o fim.
    A correção já começada (texto congelado) continua mesmo se o prazo for estendido.
    """
    if not e_professor_da_redacao(user, redacao):
        return False
    return not redacao.aguardando or prazo_encerrado(redacao, agora or timezone.now(), prazo=prazo)
