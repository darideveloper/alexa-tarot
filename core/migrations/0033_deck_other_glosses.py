"""Refresh the RWS other-person glosses (and one reversed meaning) from the fixture.

The other-person texts were rewritten in the same neutral register as the
main glosses: gender agrees with «la otra persona», never with the card name,
and no inner states are asserted.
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
            other_meaning=card["other_meaning"],
            other_reversed_meaning=card["other_reversed_meaning"],
            reversed_meaning=card["reversed_meaning"],
        )


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0032_drop_binary_ab_prompt"),
    ]

    operations = [
        migrations.RunPython(refresh, migrations.RunPython.noop),
    ]
