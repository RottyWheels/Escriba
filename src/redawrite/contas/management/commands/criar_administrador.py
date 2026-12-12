"""Cria um administrador: o sistema começa vazio (ADR 0017).

    docker compose run --rm web python manage.py criar_administrador \
        --email adm@escola.edu.br --nome "Fulana"

A senha é pedida no terminal, duas vezes. Para automação, use --no-input com a senha
na variável de ambiente REDAWRITE_SENHA_ADMIN. No primeiro login, o administrador
precisa ativar o MFA.
"""

import os
from getpass import getpass

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from redawrite.contas.models import normalizar_email
from redawrite.contas.servicos import criar_administrador

VARIAVEL_SENHA = "REDAWRITE_SENHA_ADMIN"


class Command(BaseCommand):
    help = "Cria um administrador com email verificado (o MFA é exigido no primeiro login)."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--nome", required=True)
        parser.add_argument(
            "--no-input",
            action="store_false",
            dest="interativo",
            help=f"Não pergunta a senha; lê da variável {VARIAVEL_SENHA}.",
        )

    def handle(self, *args, email, nome, interativo, **opcoes):
        email = normalizar_email(email)
        Usuario = get_user_model()
        if Usuario.objects.filter(email=email).exists():
            raise CommandError("Já existe uma conta com este email.")
        senha = self._pedir_senha() if interativo else os.environ.get(VARIAVEL_SENHA, "")
        if not senha:
            raise CommandError(f"Senha vazia. Defina {VARIAVEL_SENHA} ou rode sem --no-input.")
        try:
            validate_password(senha, Usuario(email=email, nome=nome))
        except ValidationError as erro:
            raise CommandError(" ".join(erro.messages)) from erro
        admin = criar_administrador(email, nome, senha)
        self.stdout.write(
            self.style.SUCCESS(
                f"Administrador {admin.email} criado. Ative o MFA no primeiro login."
            )
        )

    def _pedir_senha(self) -> str:
        senha = getpass("Senha: ")
        if senha != getpass("Senha (de novo): "):
            raise CommandError("As senhas não conferem.")
        return senha
