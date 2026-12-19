"""Bind an agent and a reading to a deck.

Existing rows point at `marsella`, which is what they were read with. The
fields become non-null right after the backfill. 0027 switches the seeded
agent to `rws`.
"""

import django.db.models.deletion
from django.db import migrations, models


def fill(apps, schema_editor):
    Deck = apps.get_model("core", "Deck")
    Agent = apps.get_model("core", "Agent")
    Reading = apps.get_model("core", "Reading")
    marsella = Deck.objects.get(slug="marsella")
    Agent.objects.filter(deck__isnull=True).update(deck=marsella)
    Reading.objects.filter(deck__isnull=True).update(deck=marsella)


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0024_deck"),
    ]

    operations = [
        migrations.AddField(
            model_name="agent",
            name="deck",
            field=models.ForeignKey(
                help_text="La baraja con la que lee este agente.",
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="agents",
                to="core.deck",
                verbose_name="baraja",
            ),
        ),
        migrations.AddField(
            model_name="reading",
            name="deck",
            field=models.ForeignKey(
                help_text="La baraja con la que se leyó; fija las imágenes.",
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="readings",
                to="core.deck",
                verbose_name="baraja",
            ),
        ),
        migrations.RunPython(fill, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="agent",
            name="deck",
            field=models.ForeignKey(
                help_text="La baraja con la que lee este agente.",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="agents",
                to="core.deck",
                verbose_name="baraja",
            ),
        ),
        migrations.AlterField(
            model_name="reading",
            name="deck",
            field=models.ForeignKey(
                help_text="La baraja con la que se leyó; fija las imágenes.",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="readings",
                to="core.deck",
                verbose_name="baraja",
            ),
        ),
    ]
