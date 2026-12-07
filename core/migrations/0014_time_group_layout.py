"""Split the past/present/future cards out of question 1.

Consulta and Consulta larga used to hang their three time cards from the first
question; they become a no-question group (slot 0) read before the questions,
and every question keeps a single card.
"""

from django.db import migrations

LAYOUTS = {
    "consulta": (
        ("pasado", 0),
        ("presente", 0),
        ("futuro", 0),
        ("respuesta", 1),
        ("respuesta", 2),
        ("respuesta", 3),
    ),
    "larga": (
        ("pasado", 0),
        ("presente", 0),
        ("futuro", 0),
        ("respuesta", 1),
        ("respuesta", 2),
        ("respuesta", 3),
        ("respuesta", 4),
        ("respuesta", 5),
    ),
}

LEGACY = {
    "consulta": (
        ("pasado", 1),
        ("presente", 1),
        ("futuro", 1),
        ("respuesta", 2),
        ("respuesta", 3),
    ),
    "larga": (
        ("pasado", 1),
        ("presente", 1),
        ("futuro", 1),
        ("respuesta", 2),
        ("respuesta", 3),
        ("respuesta", 4),
        ("respuesta", 5),
    ),
}


def rewrite(apps, layouts):
    Spread = apps.get_model("core", "Spread")
    SpreadPosition = apps.get_model("core", "SpreadPosition")
    for slug, positions in layouts.items():
        spread = Spread.objects.filter(slug=slug).first()
        if spread is None:
            continue
        SpreadPosition.objects.filter(spread=spread).delete()
        for order, (label, question_index) in enumerate(positions, start=1):
            SpreadPosition.objects.create(
                spread=spread,
                order=order,
                label=label,
                question_index=question_index,
            )


def forwards(apps, schema_editor):
    rewrite(apps, LAYOUTS)


def backwards(apps, schema_editor):
    rewrite(apps, LEGACY)


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0013_reading_spread_alter_reading_conversation"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
