"""Funções de política: a segunda camada de autorização (ADR 0017).

Funções puras: recebem o usuário e os objetos já carregados e respondem sim ou
não, sem consultar o banco. As views chamam estas funções (pelos mixins) e
devolvem 403 quando a resposta é não; objeto fora do escopo já deu 404 antes,
pelo `visiveis_para`.
"""

from .models import Perfil


def esta_ativo(user) -> bool:
    return bool(user.is_authenticated and user.is_active)


def e_aluno(user) -> bool:
    return esta_ativo(user) and user.perfil == Perfil.ALUNO


def e_administrador(user) -> bool:
    return esta_ativo(user) and user.perfil == Perfil.ADMINISTRADOR


def e_professor_aprovado(user) -> bool:
    return (
        esta_ativo(user)
        and user.perfil == Perfil.PROFESSOR
        and user.professor_aprovado_em is not None
    )


def e_professor_da_turma(user, turma) -> bool:
    return e_professor_aprovado(user) and turma.professor_id == user.pk


# ------------------------------------------------------------------ campus
def pode_gerenciar_campus(user) -> bool:
    """Criar, renomear e excluir campus: só o administrador (ADR 0048)."""
    return e_administrador(user)


# --------------------------------------------------------------- auditoria
def pode_consultar_auditoria(user) -> bool:
    """Ler a trilha de auditoria: só o administrador (ADR 0048)."""
    return e_administrador(user)


# ------------------------------------------------------- painel de situação
def pode_ver_situacao(user) -> bool:
    """Ver os contadores do sistema: só o administrador (ADR 0048)."""
    return e_administrador(user)


# ----------------------------------------------------- usuários e turmas
def pode_consultar_usuarios(user) -> bool:
    """Ver professores, turmas e o cadastro de uma conta: só o administrador (ADR 0048)."""
    return e_administrador(user)


def pode_redefinir_mfa(user, conta) -> bool:
    """Apagar o MFA de outra pessoa, que perdeu o segundo fator (ADR 0017 e 0048):
    o administrador, nunca sobre a própria conta."""
    return e_administrador(user) and conta.pk != user.pk


def pode_verificar_email(user, conta) -> bool:
    """Marcar à mão o email de outra conta ativa como verificado, quando a confirmação
    não chega à pessoa (ADR 0048): só o administrador."""
    return e_administrador(user) and conta.pk != user.pk and conta.is_active


# ----------------------------------------------------------------- turmas
def pode_gerenciar_turmas(user) -> bool:
    """Criar e listar as próprias turmas: só professor aprovado."""
    return e_professor_aprovado(user)


def pode_alterar_turma(user, turma) -> bool:
    """Editar, arquivar ou excluir: o professor da turma, enquanto ela não for arquivada."""
    return e_professor_da_turma(user, turma) and turma.arquivada_em is None


def pode_decidir_entrada(user, turma, aluno) -> bool:
    """Aprovar, recusar ou remover um aluno: o professor da turma pedida pelo aluno."""
    return (
        e_professor_da_turma(user, turma)
        and aluno.perfil == Perfil.ALUNO
        and aluno.turma_id == turma.pk
    )


def pode_pedir_turma(user, turma_atual) -> bool:
    """O aluno pede uma turma quando não tem nenhuma; para trocar, só quando a atual
    foi arquivada (ADR 0018, regra 7). Fora disso, só o administrador muda."""
    if not e_aluno(user):
        return False
    if user.turma_id is None:
        return True
    return turma_atual is not None and turma_atual.arquivada_em is not None


def pode_entrar_na_turma(turma) -> bool:
    """Turma arquivada não recebe pedidos."""
    return turma.arquivada_em is None


# ---------------------------------------------------------- administração
def pode_decidir_professor(user, professor) -> bool:
    """Aprovar ou recusar: o administrador, sobre um professor ainda pendente."""
    return (
        e_administrador(user)
        and professor.perfil == Perfil.PROFESSOR
        and professor.is_active
        and professor.professor_aprovado_em is None
    )


def pode_alterar_turma_de_aluno(user, aluno) -> bool:
    return e_administrador(user) and aluno.perfil == Perfil.ALUNO


# ------------------------------------------------------------------ conta
def pode_excluir_a_propria_conta(user) -> bool:
    """Aluno e professor pedem a exclusão (LGPD). O administrador não: o sistema
    ficaria sem quem aprova professores."""
    return esta_ativo(user) and user.perfil in (Perfil.ALUNO, Perfil.PROFESSOR)


def pode_atender_pedido(user, conta) -> bool:
    """Exportar ou excluir a conta de outra pessoa, a pedido dela (RF36, LGPD): o
    administrador, sobre aluno ou professor que ainda não foi anonimizado."""
    return (
        e_administrador(user)
        and conta.perfil in (Perfil.ALUNO, Perfil.PROFESSOR)
        and not conta.email.endswith("@anonimo.invalid")
    )
