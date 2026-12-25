"""Fábricas de dados de teste para contas, turmas, atividades e redações."""

import itertools
from datetime import timedelta

from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.mfa.totp.internal.auth import generate_totp_secret
from allauth.mfa.utils import encrypt
from django.contrib.auth import get_user_model
from django.utils import timezone

from escriba.atividades.models import (
    Atividade,
    AtividadeTextoMotivador,
    AtividadeTurma,
    TextoMotivador,
)
from escriba.contas.models import Campus, Perfil, Turma, VinculoTurma
from escriba.correcao.models import Correcao, MarcadorTipo
from escriba.redacoes.models import Formato, Redacao

SENHA = "senha de teste longa"  # só para os testes
_sequencia = itertools.count(1)


def ativar_mfa(usuario) -> Authenticator:
    autenticador, _ = Authenticator.objects.get_or_create(
        user=usuario,
        type=Authenticator.Type.TOTP,
        defaults={"data": {"secret": encrypt(generate_totp_secret())}},
    )
    return autenticador


def criar_usuario(perfil: str = Perfil.ALUNO, **campos):
    """Cria o usuário com o email já verificado (exigência do allauth para entrar)."""
    n = next(_sequencia)
    campos.setdefault("email", f"{perfil}{n}@exemplo.edu.br")
    campos.setdefault("nome", f"{perfil.title()} {n}")
    email = campos.pop("email")
    manager = get_user_model().objects
    if perfil == Perfil.ADMINISTRADOR:
        usuario = manager.create_superuser(email, SENHA, **campos)
    else:
        usuario = manager.create_user(email, SENHA, perfil=perfil, **campos)
    EmailAddress.objects.create(user=usuario, email=usuario.email, verified=True, primary=True)
    return usuario


def criar_aluno(turma: Turma | None = None, *, aprovado: bool = True, **campos):
    aluno = criar_usuario(Perfil.ALUNO, **campos)
    if turma is not None:
        vincular(aluno, turma, aprovado=aprovado)
    return aluno


def vincular(aluno, turma: Turma, *, aprovado: bool = True) -> VinculoTurma:
    """Põe o aluno na turma, direto no banco (pedido pendente com `aprovado=False`)."""
    return VinculoTurma.objects.create(
        aluno=aluno, turma=turma, aprovada_em=timezone.now() if aprovado else None
    )


def criar_professor(*, aprovado: bool = True, **campos):
    if aprovado:
        campos.setdefault("professor_aprovado_em", timezone.now())
    return criar_usuario(Perfil.PROFESSOR, **campos)


def criar_administrador(**campos):
    return criar_usuario(Perfil.ADMINISTRADOR, **campos)


def criar_campus(nome: str | None = None) -> Campus:
    return Campus.objects.create(nome=nome or f"Campus {next(_sequencia)}")


def criar_turma(professor=None, *, arquivada: bool = False, **campos) -> Turma:
    campos.setdefault("nome", f"Turma {next(_sequencia)}")
    campos.setdefault("campus", criar_campus())
    return Turma.objects.create(
        professor=professor or criar_professor(),
        arquivada_em=timezone.now() if arquivada else None,
        **campos,
    )


def criar_texto(autor=None, **campos) -> TextoMotivador:
    campos.setdefault("titulo", f"Texto {next(_sequencia)}")
    campos.setdefault("texto", "Texto de apoio para a redação.")
    return TextoMotivador.objects.create(autor=autor or criar_professor(), **campos)


def criar_atividade(
    autor=None, *, turmas=None, textos=None, inicio_em=None, prazo_em=None, **campos
) -> Atividade:
    """Atividade aberta por padrão: começou ontem e vence em uma semana."""
    autor = autor or criar_professor()
    agora = timezone.now()
    campos.setdefault("tema", f"Tema {next(_sequencia)}")
    campos.setdefault("categoria", "educacao")
    atividade = Atividade.objects.create(
        autor=autor,
        inicio_em=inicio_em or agora - timedelta(days=1),
        prazo_em=prazo_em or agora + timedelta(days=7),
        **campos,
    )
    for turma in turmas if turmas is not None else [criar_turma(autor)]:
        AtividadeTurma.objects.create(atividade=atividade, turma=turma)
    for ordem, texto in enumerate(textos if textos is not None else [criar_texto(autor)], 1):
        AtividadeTextoMotivador.objects.create(atividade=atividade, texto=texto, ordem=ordem)
    return atividade


def criar_redacao(aluno=None, atividade=None, **campos) -> Redacao:
    """Redação em texto, aguardando correção, gravada direto no banco (sem o serviço)."""
    if aluno is None:
        turma = atividade.turmas.first() if atividade is not None else criar_turma()
        aluno = criar_aluno(turma)
    turma = campos.get("turma") or aluno.vinculos.get().turma
    atividade = atividade or criar_atividade(turma.professor, turmas=[turma])
    agora = timezone.now()
    campos.setdefault("formato", Formato.TEXTO)
    if campos["formato"] == Formato.TEXTO:
        campos.setdefault("texto", "Texto da redação.")
    campos.setdefault("hash_conteudo", "0" * 64)
    campos.setdefault("primeiro_envio_em", agora)
    campos.setdefault("enviado_em", agora)
    campos.setdefault("turma", turma)
    return Redacao.objects.create(aluno=aluno, atividade=atividade, **campos)


def tipo(codigo: str = "ortografia") -> MarcadorTipo:
    """Tipo de marcador semeado pela migração (ortografia, gramatica, repeticao...)."""
    return MarcadorTipo.objects.get(codigo=codigo)


def criar_correcao(redacao=None, **campos) -> Correcao:
    """Correção em rascunho gravada direto no banco; a redação passa a "em correção"."""
    redacao = redacao or criar_redacao()
    if redacao.status == "aguardando":
        redacao.status = "em_correcao"
        redacao.save(update_fields=["status"])
    campos.setdefault("professor", redacao.turma.professor)
    return Correcao.objects.create(redacao=redacao, **campos)


def encerrar_prazo(atividade, *, ha=timedelta(minutes=1)) -> Atividade:
    """Põe o prazo da atividade no passado (direto no banco): a correção só começa
    depois do prazo (RN10)."""
    agora = timezone.now()
    Atividade.objects.filter(pk=atividade.pk).update(
        inicio_em=agora - timedelta(days=2), prazo_em=agora - ha
    )
    atividade.refresh_from_db()
    return atividade


def criar_redacao_vencida(aluno=None, atividade=None, **campos) -> Redacao:
    """Redação aguardando correção cuja atividade já passou do prazo (pronta para corrigir)."""
    redacao = criar_redacao(aluno, atividade, **campos)
    encerrar_prazo(redacao.atividade)
    return redacao
