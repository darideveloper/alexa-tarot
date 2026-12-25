"""Refresh RWS reversed meanings from the fixture (visual-metaphor glosses fixed)."""

import json
from pathlib import Path

from django.conf import settings
from django.db import migrations


def refresh(apps, schema_editor):
    Deck = apps.get_model("core", "Deck")
    DeckCard = apps.get_model("core", "DeckCard")
    deck = Deck.objects.filter(slug="rws").first()
    if deck is None:
        return
    path = Path(settings.BASE_DIR) / "data" / "deck-rws.json"
    cards = json.loads(path.read_text(encoding="utf-8"))
    for slug, card in cards.items():
        DeckCard.objects.filter(deck=deck, slug=slug).update(
            reversed_meaning=card["reversed_meaning"],
        )


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0035_remove_reading_synthesis"),
    ]

    operations = [
        migrations.RunPython(refresh, migrations.RunPython.noop),
    ]
