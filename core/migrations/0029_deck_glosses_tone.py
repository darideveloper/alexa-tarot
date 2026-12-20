"""Refresh the RWS meanings from data/deck-rws.json.

The glosses were rewritten in a neutral register: no colloquialisms, no
domain-locked phrasing and no imperative closings, so the reading ties the
pattern to the client's question instead of copying a fixed script.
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
            meaning=card["meaning"],
            reversed_meaning=card["reversed_meaning"],
        )


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0028_deck_descriptions_frame"),
    ]

    operations = [
        migrations.RunPython(refresh, migrations.RunPython.noop),
    ]
