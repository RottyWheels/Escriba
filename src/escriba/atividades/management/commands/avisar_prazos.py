"""Avisa os professores de que o prazo de uma atividade terminou (ADR 0047).

    docker compose run --rm web python manage.py avisar_prazos

Cobre os prazos dos últimos 7 dias e nunca avisa duas vezes do mesmo prazo, então pode
rodar quantas vezes quiser. A ideia é rodar a cada hora, agendado no deploy.
"""

from django.core.management.base import BaseCommand

from escriba.atividades.servicos import avisar_prazos_encerrados


class Command(BaseCommand):
    help = "Cria o aviso de prazo encerrado para o autor de cada atividade (ADR 0047)."

    def handle(self, *args, **opcoes):
        quantidade = avisar_prazos_encerrados()
        self.stdout.write(self.style.SUCCESS(f"{quantidade} atividade(s) verificadas."))
