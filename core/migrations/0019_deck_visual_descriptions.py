"""Add visible-image descriptions and fill them from the deck fixture.

`data/deck.json` carries `image_description` / `image_description_reversed`.
This migration fills the rows an earlier seed already created, so an existing
database matches the file. It runs once; later edits come from the admin.
"""

import json
from pathlib import Path

from django.conf import settings
from django.db import migrations, models


def fill(apps, schema_editor):
    DeckCard = apps.get_model("core", "DeckCard")
    path = Path(settings.BASE_DIR) / "data" / "deck.json"
    deck = json.loads(path.read_text(encoding="utf-8"))
    for slug, card in deck.items():
        DeckCard.objects.filter(slug=slug).update(
            image_description=card.get("image_description", ""),
            image_description_reversed=card.get("image_description_reversed", ""),
        )


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0018_seed_reading_examples"),
    ]

    operations = [
        migrations.AddField(
            model_name="deckcard",
            name="image_description",
            field=models.TextField(blank=True, verbose_name="descripción visible"),
        ),
        migrations.AddField(
            model_name="deckcard",
            name="image_description_reversed",
            field=models.TextField(
                blank=True, verbose_name="descripción visible invertida"
            ),
        ),
        migrations.RunPython(fill, migrations.RunPython.noop),
    ]
