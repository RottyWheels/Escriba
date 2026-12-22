"""Aluno em várias turmas (ADR 0049), passo 1 de 3: a tabela nova.

Os três passos ficam em migrações separadas porque o PostgreSQL não altera uma
tabela na mesma transação em que há checagens de FK adiadas pela cópia dos dados.
"""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("contas", "0002_campus_turma_vinculo")]

    operations = [
        migrations.CreateModel(
            name="VinculoTurma",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                (
                    "aprovada_em",
                    models.DateTimeField(
                        blank=True, null=True, verbose_name="entrada na turma aprovada em"
                    ),
                ),
                ("criado_em", models.DateTimeField(auto_now_add=True, verbose_name="criado em")),
                (
                    "aluno",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="vinculos",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="aluno",
                    ),
                ),
                (
                    "turma",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="vinculos",
                        to="contas.turma",
                        verbose_name="turma",
                    ),
                ),
            ],
            options={
                "verbose_name": "vínculo com a turma",
                "verbose_name_plural": "vínculos com turmas",
                "db_table": "contas_vinculo_turma",
                "ordering": ["turma__nome", "turma_id", "id"],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("aluno", "turma"), name="contas_vinculo_turma_unico"
                    )
                ],
            },
        ),
    ]
