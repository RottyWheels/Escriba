"""Apaga as contas que não confirmaram o email em 3 dias (ADR 0068).

    docker compose run --rm web python manage.py expurgar_contas_nao_confirmadas --dry-run
    docker compose run --rm web python manage.py expurgar_contas_nao_confirmadas

Pode rodar quantas vezes quiser; a ideia é rodar uma vez por dia, agendado no deploy.
"""

from django.core.management.base import BaseCommand

from escriba.contas.servicos import expurgar_contas_nao_confirmadas


class Command(BaseCommand):
    help = "Apaga as contas que não confirmaram o email no prazo (ADR 0068)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run", action="store_true", dest="simular", help="Só conta, sem apagar."
        )

    def handle(self, *args, simular, **opcoes):
        quantidade = expurgar_contas_nao_confirmadas(simular=simular)
        if simular:
            self.stdout.write(f"{quantidade} conta(s) seriam apagadas.")
        else:
            self.stdout.write(self.style.SUCCESS(f"{quantidade} conta(s) apagadas."))
