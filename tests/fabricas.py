"""Fábricas de dados de teste para contas e turmas."""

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
from escriba.contas.models import Campus, Perfil, Turma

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
    if turma is not None:
        campos["turma"] = turma
        campos["turma_aprovada_em"] = timezone.now() if aprovado else None
    return criar_usuario(Perfil.ALUNO, **campos)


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
