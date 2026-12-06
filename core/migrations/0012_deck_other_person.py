"""Add the third-person texts and port the corrected deck content.

`data/deck.json` is the seed fixture; it already carries `other_meaning` /
`other_reversed_meaning` and the Marseille corrections. This migration fills the
rows an earlier seed already created, so an existing database matches the file.
It runs once; later edits come from the admin.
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
            name=card["name"],
            keywords=", ".join(card["keywords"]),
            reversed_keywords=", ".join(card["reversed_keywords"]),
            meaning=card["meaning"],
            reversed_meaning=card["reversed_meaning"],
            lean=card["lean"],
            reversed_lean=card["reversed_lean"],
            other_meaning=card["other_meaning"],
            other_reversed_meaning=card["other_reversed_meaning"],
        )


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0011_reading_cards_help"),
    ]

    operations = [
        migrations.AddField(
            model_name="deckcard",
            name="other_meaning",
            field=models.TextField(blank=True, verbose_name="la otra persona"),
        ),
        migrations.AddField(
            model_name="deckcard",
            name="other_reversed_meaning",
            field=models.TextField(
                blank=True, verbose_name="la otra persona (invertida)"
            ),
        ),
        migrations.RunPython(fill, migrations.RunPython.noop),
    ]
