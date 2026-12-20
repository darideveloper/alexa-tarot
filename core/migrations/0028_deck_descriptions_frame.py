"""Refresh the RWS visual descriptions from data/deck-rws.json.

The upsidedown descriptions now use the reversed card's own frame: elements
that sit at the top when upright sit at the bottom edge when reversed.
"""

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
            image_description=card.get("image_description", ""),
            image_description_reversed=card.get("image_description_reversed", ""),
        )


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0027_agent_deck_rws"),
    ]

    operations = [
        migrations.RunPython(refresh, migrations.RunPython.noop),
    ]
