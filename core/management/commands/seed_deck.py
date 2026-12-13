"""Seed the 78 cards and the five spreads into the database.

Safe by default: creates what is missing by slug and reports the counts, so an
operator's edits are never overwritten. `--force` is the deliberate reset: it
rewrites every seeded row, including `active` and the spread positions.

The card fixture is `data/deck.json`; it is read here and in the data
migration, never at runtime. Never run this on deploy.
"""

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.constants import LEANS, MAJOR_CARDS, RANKS, SUIT_CARDS, SUITS, TOTAL_CARDS
from core.models import DeckCard, Spread, SpreadPosition

FIXTURE_PATH = Path(settings.BASE_DIR) / "data" / "deck.json"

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
            ("pasado", 0),
            ("presente", 0),
            ("futuro", 0),
            ("respuesta", 1),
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
            ("pasado", 0),
            ("presente", 0),
            ("futuro", 0),
            ("respuesta", 1),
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


class SeedError(Exception):
    """The fixture is missing, malformed or inconsistent."""


def _fail(slug, reason):
    raise SeedError(f"{slug}: {reason}")


def validate_card(slug, card):
    """The coherence the model enforces, checked before the DB is touched."""
    if not isinstance(card, dict):
        _fail(slug, "not an object")
    for field in ("name", "meaning", "reversed_meaning"):
        value = card.get(field)
        if not isinstance(value, str) or not value.strip():
            _fail(slug, f"missing {field}")
    for field in ("keywords", "reversed_keywords"):
        value = card.get(field)
        if not isinstance(value, list) or not value:
            _fail(slug, f"missing {field}")
        if not all(isinstance(word, str) and word.strip() for word in value):
            _fail(slug, f"empty word in {field}")
    for field in ("lean", "reversed_lean"):
        if card.get(field) not in LEANS:
            _fail(slug, f"missing or unknown {field}")
    for field in ("other_meaning", "other_reversed_meaning"):
        value = card.get(field)
        if not isinstance(value, str) or not value.strip():
            _fail(slug, f"missing {field}")
    for field in ("image_description", "image_description_reversed"):
        value = card.get(field, "")
        if not isinstance(value, str):
            _fail(slug, f"{field} must be text")
        if value.strip() and not 10 <= len(value.split()) <= 60:
            _fail(slug, f"{field} must have 10-60 words")
    if card.get("arcana") == "mayor":
        number = card.get("number")
        if not isinstance(number, int) or not 0 <= number <= 21:
            _fail(slug, "major without a number 0-21")
    elif card.get("arcana") == "menor":
        if card.get("suit") not in SUITS:
            _fail(slug, "minor without a known suit")
        if card.get("rank") not in RANKS:
            _fail(slug, "minor without a known rank")
    else:
        _fail(slug, "arcana must be mayor or menor")


def validate(data):
    if not isinstance(data, dict):
        raise SeedError("deck: not an object")
    if len(data) != TOTAL_CARDS:
        raise SeedError(f"deck: {len(data)} cards, expected {TOTAL_CARDS}")
    for slug, card in data.items():
        validate_card(slug, card)
    majors = sum(1 for card in data.values() if card["arcana"] == "mayor")
    if majors != MAJOR_CARDS:
        raise SeedError(f"deck: {majors} majors, expected {MAJOR_CARDS}")
    for suit in SUITS:
        count = sum(
            1
            for card in data.values()
            if card["arcana"] == "menor" and card["suit"] == suit
        )
        if count != SUIT_CARDS:
            raise SeedError(f"deck: {count} {suit}, expected {SUIT_CARDS}")
    return data


def _reject_duplicates(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise SeedError(f"duplicate key in the deck: {key}")
        data[key] = value
    return data


def load_fixture(path=None):
    """Read and validate `data/deck.json`; the database is never touched."""
    path = Path(path or FIXTURE_PATH)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise SeedError(f"deck file not found: {path}")
    try:
        data = json.loads(text, object_pairs_hook=_reject_duplicates)
    except json.JSONDecodeError as exc:
        raise SeedError(f"deck is not valid JSON: {exc}")
    return validate(data)


def card_values(slug, card):
    return {
        "slug": slug,
        "name": card["name"],
        "arcana": card["arcana"],
        "suit": card.get("suit", ""),
        "rank": card.get("rank", ""),
        "number": card.get("number"),
        "keywords": ", ".join(card["keywords"]),
        "reversed_keywords": ", ".join(card["reversed_keywords"]),
        "image_description": card.get("image_description", ""),
        "image_description_reversed": card.get("image_description_reversed", ""),
        "meaning": card["meaning"],
        "reversed_meaning": card["reversed_meaning"],
        "other_meaning": card["other_meaning"],
        "other_reversed_meaning": card["other_reversed_meaning"],
        "lean": card["lean"],
        "reversed_lean": card["reversed_lean"],
    }


class Command(BaseCommand):
    help = "Crea las 78 cartas y las cinco tiradas que falten (nunca sobrescribe sin --force)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Reescribe las filas sembradas, incluido su estado activo.",
        )

    def handle(self, *args, **options):
        force = options["force"]
        try:
            fixture = load_fixture()
        except SeedError as exc:
            raise CommandError(str(exc))

        with transaction.atomic():
            cards_created, cards_updated = self.seed_cards(fixture, force)
            spreads_created, spreads_updated = self.seed_spreads(force)

        self.stdout.write(
            f"cartas: {cards_created} nuevas, {cards_updated} actualizadas; "
            f"tiradas: {spreads_created} nuevas, {spreads_updated} actualizadas"
        )

    def seed_cards(self, fixture, force):
        created = updated = 0
        for slug, card in fixture.items():
            values = card_values(slug, card)
            existing = DeckCard.objects.filter(slug=slug).first()
            if existing is None:
                card = DeckCard(**values)
                card.full_clean()
                card.save()
                created += 1
            elif force:
                for field, value in values.items():
                    setattr(existing, field, value)
                existing.active = True
                existing.full_clean()
                existing.save()
                updated += 1
        return created, updated

    def seed_spreads(self, force):
        created = updated = 0
        for spec in SPREADS:
            spread = Spread.objects.filter(slug=spec["slug"]).first()
            values = {
                "name": spec["name"],
                "kind": spec["kind"],
                "is_sample": spec["is_sample"],
            }
            if spread is None:
                spread = Spread(slug=spec["slug"], **values)
                spread.save()
                created += 1
            elif force:
                for field, value in values.items():
                    setattr(spread, field, value)
                spread.active = True
                spread.save()
                spread.positions.all().delete()
                updated += 1
            else:
                continue
            self.seed_positions(spread, spec["positions"])
        return created, updated

    def seed_positions(self, spread, positions):
        for order, (label, question_index) in enumerate(positions, start=1):
            SpreadPosition.objects.create(
                spread=spread,
                order=order,
                label=label,
                question_index=question_index,
            )
        spread.full_clean()
