"""Semeia os tipos de marcador (RF21 a RF24 e RNF12).

Cada tipo tem cor e um estilo não cromático próprio: nenhum se distingue só
pela cor. As cores são os pigmentos do design system (ADR 0013), com contraste
anotado em `static_src/css/app.css`.
"""

from django.db import migrations

TIPOS = [
    # código, nome, sigla, cor, estilo
    ("ortografia", "Ortografia", "ORT", "#a8381c", "ondulado"),
    ("gramatica", "Gramática", "GRA", "#1d5c8c", "duplo"),
    ("repeticao", "Repetição", "REP", "#8a5a00", "tracejado"),
    ("estrutura", "Estrutura", "EST", "#4a3d8f", "pontilhado"),
    ("argumentacao", "Argumentação", "ARG", "#2e6b4a", "continuo"),
]


def semear(apps, schema_editor):
    MarcadorTipo = apps.get_model("correcao", "MarcadorTipo")
    for ordem, (codigo, nome, sigla, cor, estilo) in enumerate(TIPOS, 1):
        MarcadorTipo.objects.update_or_create(
            codigo=codigo,
            defaults={"nome": nome, "sigla": sigla, "cor": cor, "estilo": estilo, "ordem": ordem},
        )


def remover(apps, schema_editor):
    MarcadorTipo = apps.get_model("correcao", "MarcadorTipo")
    MarcadorTipo.objects.filter(codigo__in=[codigo for codigo, *_ in TIPOS]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("correcao", "0001_inicial"),
    ]

    operations = [
        migrations.RunPython(semear, remover),
    ]
