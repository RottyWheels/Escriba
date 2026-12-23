"""Apaga as denúncias e os casos de abuso com mais de 5 anos (ADR 0026 e 0061).

    docker compose run --rm web python manage.py excluir_denuncias_vencidas --dry-run
    docker compose run --rm web python manage.py excluir_denuncias_vencidas

Pode rodar quantas vezes quiser; a ideia é rodar uma vez por dia, agendado no deploy.
"""

from django.core.management.base import BaseCommand

from escriba.denuncias.abuso import excluir_casos_vencidos
from escriba.denuncias.servicos import excluir_vencidas


class Command(BaseCommand):
    help = "Apaga as denúncias e os casos de abuso com mais de 5 anos (ADR 0026 e 0061)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run", action="store_true", dest="simular", help="Só conta, sem apagar."
        )

    def handle(self, *args, simular, **opcoes):
        quantidade = excluir_vencidas(simular=simular)
        casos = excluir_casos_vencidos(simular=simular)
        if simular:
            self.stdout.write(f"{quantidade} denúncia(s) vencida(s) seriam apagadas.")
            self.stdout.write(f"{casos} caso(s) de abuso vencido(s) seriam apagados.")
        else:
            self.stdout.write(self.style.SUCCESS(f"{quantidade} denúncia(s) vencida(s) apagadas."))
            self.stdout.write(self.style.SUCCESS(f"{casos} caso(s) de abuso vencido(s) apagados."))
