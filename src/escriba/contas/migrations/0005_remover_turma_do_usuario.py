"""Passo 3 de 3: tira a turma única de `contas_usuario`."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("contas", "0004_copiar_vinculos")]

    operations = [
        migrations.RemoveConstraint(
            model_name="usuario", name="contas_usuario_turma_aprovada_com_turma"
        ),
        migrations.RemoveConstraint(model_name="usuario", name="contas_usuario_turma_so_aluno"),
        migrations.RemoveField(model_name="usuario", name="turma"),
        migrations.RemoveField(model_name="usuario", name="turma_aprovada_em"),
    ]
