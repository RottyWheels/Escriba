"""Manda a cada professor o resumo das redações novas (ADR 0057).

    docker compose run --rm web python manage.py enviar_resumo_diario --dry-run
    docker compose run --rm web python manage.py enviar_resumo_diario

Uma redação entra num resumo só, então repetir o comando não duplica. A ideia é rodar
uma vez por dia, de manhã, agendado no deploy.
"""

from django.core.management.base import BaseCommand, CommandError

from escriba.redacoes.servicos import enviar_resumos_diarios


class Command(BaseCommand):
    help = "Envia o resumo diário das redações novas aos professores (ADR 0057)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run", action="store_true", dest="simular", help="Só conta, sem enviar."
        )

    def handle(self, *args, simular, **opcoes):
        enviados, falhas = enviar_resumos_diarios(simular=simular)
        if simular:
            self.stdout.write(f"{enviados} email(s) seriam enviados.")
            return
        self.stdout.write(self.style.SUCCESS(f"{enviados} email(s) enviados."))
        if falhas:
            # Sai com erro para o agendador perceber.
            raise CommandError(f"{falhas} envio(s) falharam; veja o log.")
