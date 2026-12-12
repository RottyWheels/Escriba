"""Cria a tabela do cache no banco (CACHES em settings/base.py).

Fica numa migração para valer em todo lugar onde o migrate roda: Compose de
desenvolvimento, testes, CI e deploy, sem lembrar de rodar createcachetable.
"""

from django.core.management import call_command
from django.db import migrations

TABELA = "nucleo_cache"


def criar(apps, schema_editor):
    call_command("createcachetable", database=schema_editor.connection.alias, verbosity=0)


def apagar(apps, schema_editor):
    schema_editor.execute(f"DROP TABLE IF EXISTS {TABELA}")


class Migration(migrations.Migration):
    dependencies = [
        ("nucleo", "0002_evento_auditoria_imutavel"),
    ]

    operations = [
        migrations.RunPython(criar, apagar),
    ]
