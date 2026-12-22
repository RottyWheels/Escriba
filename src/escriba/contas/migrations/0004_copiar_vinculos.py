"""Passo 2 de 3: copia a turma de cada aluno (aprovada ou pendente) para a tabela nova.

A volta grava em `contas_usuario` uma turma por aluno: a aprovada há mais tempo ou,
sem nenhuma aprovada, o pedido mais antigo. As demais se perdem na volta.
"""

from django.db import migrations


def copiar(apps, schema_editor):
    Usuario = apps.get_model("contas", "Usuario")
    VinculoTurma = apps.get_model("contas", "VinculoTurma")
    banco = schema_editor.connection.alias
    alunos = Usuario.objects.using(banco).filter(turma__isnull=False)
    VinculoTurma.objects.using(banco).bulk_create(
        VinculoTurma(aluno_id=pk, turma_id=turma_id, aprovada_em=aprovada_em)
        for pk, turma_id, aprovada_em in alunos.values_list("pk", "turma_id", "turma_aprovada_em")
    )


def voltar(apps, schema_editor):
    Usuario = apps.get_model("contas", "Usuario")
    VinculoTurma = apps.get_model("contas", "VinculoTurma")
    banco = schema_editor.connection.alias
    # No PostgreSQL, a ordem crescente põe os nulos (pendentes) no fim.
    vinculos = VinculoTurma.objects.using(banco).order_by("aluno_id", "aprovada_em", "pk")
    gravados = set()
    for vinculo in vinculos.iterator():
        if vinculo.aluno_id in gravados:
            continue
        gravados.add(vinculo.aluno_id)
        Usuario.objects.using(banco).filter(pk=vinculo.aluno_id).update(
            turma_id=vinculo.turma_id, turma_aprovada_em=vinculo.aprovada_em
        )
    VinculoTurma.objects.using(banco).all().delete()


class Migration(migrations.Migration):
    dependencies = [("contas", "0003_vinculoturma")]

    operations = [migrations.RunPython(copiar, voltar)]
