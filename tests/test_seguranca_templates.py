"""Varreduras de segurança do ADR 0016: nada de |safe, mark_safe ou csrf_exempt
fora da lista de exceções, e formulários com CSRF de verdade."""

import re
from pathlib import Path

import pytest
from django.urls import reverse

from .fabricas import criar_aluno, criar_turma

FONTE = Path(__file__).resolve().parent.parent / "src"
PADRAO = re.compile(r"\|\s*safe\b|mark_safe|csrf_exempt|autoescape\s+off|SafeString")
# arquivo relativo a src/ -> motivo
EXCECOES: dict[str, str] = {}


def test_sem_escape_desligado_nem_csrf_exempt():
    achados = [
        f"{arquivo.relative_to(FONTE)}:{numero}: {linha.strip()}"
        for arquivo in FONTE.rglob("*")
        if arquivo.suffix in {".py", ".html", ".txt"}
        and str(arquivo.relative_to(FONTE).as_posix()) not in EXCECOES
        for numero, linha in enumerate(arquivo.read_text(encoding="utf-8").splitlines(), 1)
        if PADRAO.search(linha)
    ]
    assert achados == [], "\n".join(achados)


@pytest.mark.django_db
def test_post_sem_token_csrf_e_recusado(client_csrf):
    turma = criar_turma()
    aluno = criar_aluno(turma, aprovado=False)
    client_csrf.force_login(turma.professor)
    from .fabricas import ativar_mfa

    ativar_mfa(turma.professor)
    url = reverse("contas:turma_aprovar_aluno", args=[turma.pk, aluno.pk])
    assert client_csrf.post(url).status_code == 403
    aluno.refresh_from_db()
    assert aluno.entrada_pendente
