"""Apaga o MFA de um administrador que perdeu o autenticador e os códigos (ADR 0048).

    docker compose run --rm web python manage.py recuperar_administrador \\
        --email adm@escola.edu.br

Na tela, ninguém redefine o próprio MFA; este comando serve quando não há outro
administrador para fazer isso. Ele pede o email de novo como confirmação (ou use
--no-input), encerra as sessões da conta e avisa por email. A senha não muda: para
ela existe "Esqueci a senha". No próximo login, o administrador ativa o MFA outra vez.
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from escriba.contas.models import normalizar_email
from escriba.contas.servicos import ErroDeRegra, recuperar_mfa_de_administrador


class Command(BaseCommand):
    help = "Apaga o MFA de um administrador que perdeu o autenticador e os códigos."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument(
            "--no-input",
            action="store_false",
            dest="interativo",
            help="Não pede a confirmação.",
        )

    def handle(self, *args, email, interativo, **opcoes):
        email = normalizar_email(email)
        conta = get_user_model().objects.filter(email=email).first()
        if conta is None:
            raise CommandError("Não existe conta com este email.")
        if interativo:
            confirmacao = input("Digite o email de novo para confirmar: ")
            if normalizar_email(confirmacao) != email:
                raise CommandError("Os emails não conferem. Nada foi alterado.")
        try:
            recuperar_mfa_de_administrador(conta)
        except ErroDeRegra as erro:
            raise CommandError(str(erro)) from erro
        self.stdout.write(
            self.style.SUCCESS(f"MFA de {conta.email} apagado. Ative de novo no próximo login.")
        )
