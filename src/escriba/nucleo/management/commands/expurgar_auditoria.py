"""Apaga da trilha de auditoria os eventos com o prazo de guarda vencido (ADR 0026).

    docker compose run --rm web python manage.py expurgar_auditoria --dry-run
    docker compose run --rm web python manage.py expurgar_auditoria

Registros de acesso (login e falhas de login e de MFA) ficam 1 ano; os demais
eventos, 5 anos. Nenhum evento com menos de 183 dias sai, nem por engano: o gatilho
do banco recusa. Pode rodar quantas vezes quiser; a ideia é rodar uma vez por dia,
agendado no deploy.
"""

from django.core.management.base import BaseCommand

from escriba.nucleo.servicos import expurgar_auditoria_vencida


class Command(BaseCommand):
    help = "Apaga os eventos de auditoria com o prazo de guarda vencido (ADR 0026)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run", action="store_true", dest="simular", help="Só conta, sem apagar."
        )

    def handle(self, *args, simular, **opcoes):
        quantidade = expurgar_auditoria_vencida(simular=simular)
        if simular:
            self.stdout.write(f"{quantidade} evento(s) de auditoria seriam apagados.")
        else:
            self.stdout.write(self.style.SUCCESS(f"{quantidade} evento(s) de auditoria apagados."))
