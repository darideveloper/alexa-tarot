"""Seed the 78 Rider-Waite-Smith cards into the `rws` deck.

The cards come from `data/deck-rws.json`, the same fixture `seed_deck --deck rws`
reads, so a fresh database migrates without service code. Existing rows are
updated in place, matching 0010's behaviour for the Marsella deck.
"""

import json
from pathlib import Path

from django.conf import settings
from django.db import migrations


def seed(apps, schema_editor):
    Deck = apps.get_model("core", "Deck")
    DeckCard = apps.get_model("core", "DeckCard")
    deck = Deck.objects.filter(slug="rws").first()
    if deck is None:
        return
    path = Path(settings.BASE_DIR) / "data" / "deck-rws.json"
    cards = json.loads(path.read_text(encoding="utf-8"))
    for slug, card in cards.items():
        DeckCard.objects.update_or_create(
            deck=deck,
            slug=slug,
            defaults={
                "name": card["name"],
                "arcana": card["arcana"],
                "suit": card.get("suit", ""),
                "rank": card.get("rank", ""),
                "number": card.get("number"),
                "keywords": ", ".join(card["keywords"]),
                "reversed_keywords": ", ".join(card["reversed_keywords"]),
                "image_description": card.get("image_description", ""),
                "image_description_reversed": card.get(
                    "image_description_reversed", ""
                ),
                "meaning": card["meaning"],
                "reversed_meaning": card["reversed_meaning"],
                "other_meaning": card["other_meaning"],
                "other_reversed_meaning": card["other_reversed_meaning"],
                "lean": card["lean"],
                "reversed_lean": card["reversed_lean"],
                "active": True,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0025_deck_fks"),
    ]

    operations = [
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
