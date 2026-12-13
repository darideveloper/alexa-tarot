"""Tarot deck: the 78 cards and the spreads, read from the database.

The data migration and `manage.py seed_deck` fill the rows; the admin edits
them. Card slugs never change between releases because stored readings cite
them (docs/plan-arquitectura.md §11).
"""

import random

from core.models import DeckCard, Spread

LEAN_LABELS = {"si": "sí", "no": "no", "depende": "depende"}


class DeckError(Exception):
    """The deck or the spread is empty, missing or inactive."""


def _catalog():
    """Every active card keyed by slug, in the shape the reading engine uses."""
    return {
        card.slug: {
            "id": card.slug,
            "name": card.name,
            "arcana": card.arcana,
            "suit": card.suit,
            "rank": card.rank,
            "number": card.number,
            "keywords": card.keyword_list,
            "reversed_keywords": card.reversed_keyword_list,
            "image_description": card.image_description,
            "image_description_reversed": card.image_description_reversed,
            "meaning": card.meaning,
            "reversed_meaning": card.reversed_meaning,
            "other_meaning": card.other_meaning,
            "other_reversed_meaning": card.other_reversed_meaning,
            "lean": card.lean,
            "reversed_lean": card.reversed_lean,
        }
        for card in DeckCard.objects.filter(active=True)
    }


def load():
    """Read every active card from the database; no cache."""
    data = _catalog()
    if not data:
        raise DeckError(
            "the deck is empty: run `manage.py migrate` or `manage.py seed_deck`"
        )
    return data


def card(slug):
    data = load()
    try:
        return data[slug]
    except KeyError:
        raise DeckError(f"unknown or inactive card: {slug}")


def _resolve_spread(spread):
    if isinstance(spread, Spread):
        return spread
    found = Spread.objects.filter(slug=spread, active=True).first()
    if found is None:
        raise DeckError(f"unknown or inactive spread: {spread}")
    return found


def positions(spread, question_index=None):
    """The labels of a spread, or only those of one question slot."""
    spread = _resolve_spread(spread)
    slots = spread.positions.all()
    if question_index is not None:
        slots = slots.filter(question_index=question_index)
    labels = list(slots.values_list("label", flat=True))
    if not labels:
        raise DeckError(
            f"spread {spread.slug} has no positions for question {question_index}"
        )
    return labels


REVERSED_CHANCE = 0.5


def draw(positions, rng=None, exclude=()):
    """Draw one spread (a slug) or an explicit list of positions.

    Cards are unique inside a draw and never come from `exclude`, so a session
    can pass the ids it already used.
    """
    if isinstance(positions, str):
        positions = list(
            _resolve_spread(positions).positions.values_list("label", flat=True)
        )
    positions = list(positions)
    if not positions:
        raise DeckError("a draw needs at least one position")
    if rng is None:
        rng = random.SystemRandom()
    data = load()
    excluded = set(exclude or ())
    available = [slug for slug in data if slug not in excluded]
    if len(available) < len(positions):
        raise DeckError(
            f"not enough cards left: {len(available)} for {len(positions)} positions"
        )
    ids = rng.sample(available, len(positions))
    return [
        {
            "id": slug,
            "name": data[slug]["name"],
            "position": position,
            "reversed": rng.random() < REVERSED_CHANCE,
        }
        for slug, position in zip(ids, positions)
    ]


def draw_spread(spread, question_index=None, exclude=(), rng=None):
    """Draw the whole spread, or only the positions of one question slot."""
    return draw(
        positions(spread, question_index),
        rng=rng,
        exclude=exclude,
    )
