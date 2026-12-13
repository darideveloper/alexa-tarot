"""Refresh visual descriptions with corrected flower/leaf positions.

`data/deck.json` carries the corrected `image_description` /
`image_description_reversed`. This migration updates only those two
fields by slug, following `0022`. It runs once; later edits come from
the admin.
"""

import json
from pathlib import Path

from django.conf import settings
from django.db import migrations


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
        ("core", "0022_deck_visual_sentences_pips"),
    ]

    operations = [
        migrations.RunPython(fill, migrations.RunPython.noop),
    ]
