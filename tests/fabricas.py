"""Fábricas de dados de teste para contas e turmas."""

import itertools

from django.contrib.auth import get_user_model
from django.utils import timezone

from redawrite.contas.models import Campus, Perfil, Turma

SENHA = "senha de teste longa"  # só para os testes
_sequencia = itertools.count(1)


def criar_usuario(perfil: str = Perfil.ALUNO, **campos):
    n = next(_sequencia)
    campos.setdefault("email", f"{perfil}{n}@exemplo.edu.br")
    campos.setdefault("nome", f"{perfil.title()} {n}")
    email = campos.pop("email")
    manager = get_user_model().objects
    if perfil == Perfil.ADMINISTRADOR:
        return manager.create_superuser(email, SENHA, **campos)
    return manager.create_user(email, SENHA, perfil=perfil, **campos)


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
