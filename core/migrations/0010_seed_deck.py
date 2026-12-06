"""Seed the 78 cards and the five spreads.

The five spreads are hardcoded on purpose: the layout must still be created on a
fresh database after `core/services/catalog.py` and `deck.SHAPES` are deleted.
The cards come from `data/deck.json`, which the Dockerfile copies.
"""

import json
from pathlib import Path

from django.conf import settings
from django.db import migrations

SPREADS = (
    {
        "slug": "muestra",
        "name": "Muestra",
        "kind": "questions",
        "is_sample": True,
        "positions": (("la situación", 1),),
    },
    {
        "slug": "sino",
        "name": "Sí o no",
        "kind": "binary",
        "is_sample": False,
        "positions": (("respuesta", 1), ("respuesta", 2), ("respuesta", 3)),
    },
    {
        "slug": "consulta",
        "name": "Consulta",
        "kind": "questions",
        "is_sample": False,
        "positions": (
            ("pasado", 1),
            ("presente", 1),
            ("futuro", 1),
            ("respuesta", 2),
            ("respuesta", 3),
        ),
    },
    {
        "slug": "larga",
        "name": "Consulta larga",
        "kind": "questions",
        "is_sample": False,
        "positions": (
            ("pasado", 1),
            ("presente", 1),
            ("futuro", 1),
            ("respuesta", 2),
            ("respuesta", 3),
            ("respuesta", 4),
            ("respuesta", 5),
        ),
    },
    {
        "slug": "amor",
        "name": "Lectura de amor",
        "kind": "narrative",
        "is_sample": False,
        "positions": (
            ("Tú en la relación", 0),
            ("La otra persona", 0),
            ("El vínculo", 0),
            ("Lo que no estás viendo", 0),
            ("El consejo", 0),
            ("Hacia dónde va", 0),
        ),
    },
)


def seed(apps, schema_editor):
    DeckCard = apps.get_model("core", "DeckCard")
    Spread = apps.get_model("core", "Spread")
    SpreadPosition = apps.get_model("core", "SpreadPosition")

    path = Path(settings.BASE_DIR) / "data" / "deck.json"
    deck = json.loads(path.read_text(encoding="utf-8"))
    for slug, card in deck.items():
        DeckCard.objects.create(
            slug=slug,
            name=card["name"],
            arcana=card["arcana"],
            suit=card.get("suit", ""),
            rank=card.get("rank", ""),
            number=card.get("number"),
            keywords=", ".join(card["keywords"]),
            reversed_keywords=", ".join(card["reversed_keywords"]),
            meaning=card["meaning"],
            reversed_meaning=card["reversed_meaning"],
            lean=card["lean"],
            reversed_lean=card["reversed_lean"],
        )

    for spec in SPREADS:
        spread = Spread.objects.create(
            slug=spec["slug"],
            name=spec["name"],
            kind=spec["kind"],
            is_sample=spec["is_sample"],
        )
        for order, (label, question_index) in enumerate(spec["positions"], start=1):
            SpreadPosition.objects.create(
                spread=spread,
                order=order,
                label=label,
                question_index=question_index,
            )


def unseed(apps, schema_editor):
    apps.get_model("core", "Spread").objects.all().delete()
    apps.get_model("core", "DeckCard").objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0009_deck"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
