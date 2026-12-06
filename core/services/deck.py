"""Tarot deck: the 78 card definitions and their validation.

The cards are data (`data/deck.json`); this module validates and reads them.
Card ids are the JSON keys and never change between releases
(docs/plan-arquitectura.md §11).
"""

import json
import random
from pathlib import Path

DECK_PATH = Path(__file__).resolve().parents[2] / "data" / "deck.json"

SUITS = ("bastos", "copas", "espadas", "oros")
RANKS = (
    "01", "02", "03", "04", "05", "06", "07", "08", "09", "10",
    "sota", "caballo", "reina", "rey",
)
LEANS = ("si", "no", "depende")
LEAN_LABELS = {"si": "sí", "no": "no", "depende": "depende"}
TOTAL_CARDS = 78
MAJOR_CARDS = 22
SUIT_CARDS = 14


class DeckError(Exception):
    """The deck data is missing, malformed or inconsistent."""


def _fail(card_id, reason):
    raise DeckError(f"{card_id}: {reason}")


def _validate_card(card_id, card):
    if not isinstance(card, dict):
        _fail(card_id, "not an object")
    for field in ("name", "meaning", "reversed_meaning"):
        value = card.get(field)
        if not isinstance(value, str) or not value.strip():
            _fail(card_id, f"missing {field}")
    for field in ("keywords", "reversed_keywords"):
        value = card.get(field)
        if not isinstance(value, list) or not value:
            _fail(card_id, f"missing {field}")
        if not all(isinstance(word, str) and word.strip() for word in value):
            _fail(card_id, f"empty word in {field}")
    for field in ("lean", "reversed_lean"):
        if card.get(field) not in LEANS:
            _fail(card_id, f"missing or unknown {field}")
    for field in ("other_meaning", "other_reversed_meaning"):
        value = card.get(field)
        if not isinstance(value, str) or not value.strip():
            _fail(card_id, f"missing {field}")
    arcana = card.get("arcana")
    if arcana == "mayor":
        number = card.get("number")
        if not isinstance(number, int) or not 0 <= number <= 21:
            _fail(card_id, "major without a number 0-21")
    elif arcana == "menor":
        if card.get("suit") not in SUITS:
            _fail(card_id, "minor without a known suit")
        if card.get("rank") not in RANKS:
            _fail(card_id, "minor without a known rank")
    else:
        _fail(card_id, "arcana must be mayor or menor")


def _validate(data):
    if not isinstance(data, dict):
        raise DeckError("deck: not an object")
    if len(data) != TOTAL_CARDS:
        raise DeckError(f"deck: {len(data)} cards, expected {TOTAL_CARDS}")
    for card_id, card in data.items():
        _validate_card(card_id, card)
    majors = sum(1 for card in data.values() if card["arcana"] == "mayor")
    if majors != MAJOR_CARDS:
        raise DeckError(f"deck: {majors} majors, expected {MAJOR_CARDS}")
    for suit in SUITS:
        count = sum(
            1
            for card in data.values()
            if card["arcana"] == "menor" and card["suit"] == suit
        )
        if count != SUIT_CARDS:
            raise DeckError(f"deck: {count} {suit}, expected {SUIT_CARDS}")
    return data


def _reject_duplicates(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise DeckError(f"duplicate key in the deck: {key}")
        data[key] = value
    return data


def load():
    """Read and validate the whole deck; every call reads the file."""
    try:
        text = DECK_PATH.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise DeckError(f"deck file not found: {DECK_PATH}")
    try:
        data = json.loads(text, object_pairs_hook=_reject_duplicates)
    except json.JSONDecodeError as exc:
        raise DeckError(f"deck is not valid JSON: {exc}")
    return _validate(data)


def card(card_id):
    try:
        return load()[card_id]
    except KeyError:
        raise DeckError(f"unknown card: {card_id}")


SHAPES = {
    "muestra": ["la situación"],
    "sino": ["respuesta", "respuesta", "respuesta"],
    "consulta": ["pasado", "presente", "futuro", "respuesta", "respuesta"],
    "larga": [
        "pasado",
        "presente",
        "futuro",
        "respuesta",
        "respuesta",
        "respuesta",
        "respuesta",
    ],
    "amor": [
        "Tú en la relación",
        "La otra persona",
        "El vínculo",
        "Lo que no estás viendo",
        "El consejo",
        "Hacia dónde va",
    ],
}

REVERSED_CHANCE = 0.5


def draw(positions, rng=None, exclude=()):
    """Draw one spread for `positions` (a list, or one of SHAPES for inspection).

    Cards are unique inside a draw and never come from `exclude`, so a session
    can pass the ids it already used.
    """
    if isinstance(positions, str):
        shape = positions
        positions = SHAPES.get(shape)
        if positions is None:
            raise DeckError(f"unknown shape: {shape}")
    positions = list(positions)
    if rng is None:
        rng = random.SystemRandom()
    data = load()
    excluded = set(exclude or ())
    available = [card_id for card_id in data if card_id not in excluded]
    if len(available) < len(positions):
        raise DeckError(
            f"not enough cards left: {len(available)} for {len(positions)} positions"
        )
    ids = rng.sample(available, len(positions))
    return [
        {
            "id": card_id,
            "name": data[card_id]["name"],
            "position": position,
            "reversed": rng.random() < REVERSED_CHANCE,
        }
        for card_id, position in zip(ids, positions)
    ]
