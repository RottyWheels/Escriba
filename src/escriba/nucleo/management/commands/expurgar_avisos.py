"""Apaga os avisos do sininho com o prazo de guarda vencido (ADR 0047).

    docker compose run --rm web python manage.py expurgar_avisos --dry-run
    docker compose run --rm web python manage.py expurgar_avisos

Avisos lidos ficam 30 dias; os não lidos, 90. Pode rodar quantas vezes quiser; a
ideia é rodar uma vez por dia, agendado no deploy.
"""

from django.core.management.base import BaseCommand

from escriba.nucleo.servicos import expurgar_avisos


class Command(BaseCommand):
    help = "Apaga os avisos com o prazo de guarda vencido (ADR 0047)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run", action="store_true", dest="simular", help="Só conta, sem apagar."
        )

    def handle(self, *args, simular, **opcoes):
        quantidade = expurgar_avisos(simular=simular)
        if simular:
            self.stdout.write(f"{quantidade} aviso(s) seriam apagados.")
        else:
            self.stdout.write(self.style.SUCCESS(f"{quantidade} aviso(s) apagados."))
