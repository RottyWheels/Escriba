"""Apaga os rascunhos de atividades encerradas há mais de 30 dias (ADR 0050).

    docker compose run --rm web python manage.py expurgar_rascunhos --dry-run
    docker compose run --rm web python manage.py expurgar_rascunhos

Pode rodar quantas vezes quiser; a ideia é rodar uma vez por dia, agendado no deploy.
"""

from django.core.management.base import BaseCommand

from escriba.redacoes.servicos import expurgar_rascunhos


class Command(BaseCommand):
    help = "Apaga os rascunhos com o prazo de guarda vencido (ADR 0050)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run", action="store_true", dest="simular", help="Só conta, sem apagar."
        )

    def handle(self, *args, simular, **opcoes):
        quantidade = expurgar_rascunhos(simular=simular)
        if simular:
            self.stdout.write(f"{quantidade} rascunho(s) seriam apagados.")
        else:
            self.stdout.write(self.style.SUCCESS(f"{quantidade} rascunho(s) apagados."))
