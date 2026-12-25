"""Tarot decks: the 78 cards of a deck, read from the database.

Two decks share one table: `marsella` and `rws`. A card slug is stable and
unique inside its deck, because stored readings cite it. `data/deck.json` and
`data/deck-rws.json` are the seed fixtures; the runtime never reads them.
"""

import random

from core.models import Deck, DeckCard, Spread

LEAN_LABELS = {"si": "sí", "no": "no", "depende": "depende"}

IMAGE_ROOT = "cards"


class DeckError(Exception):
    """The deck or the spread is empty, missing or inactive."""


def resolve(deck):
    """A `Deck` row from a `Deck` or a slug. Inactive or unknown raises."""
    if isinstance(deck, Deck):
        if not deck.active:
            raise DeckError(f"inactive deck: {deck.slug}")
        return deck
    found = Deck.objects.filter(slug=deck, active=True).first()
    if found is None:
        raise DeckError(f"unknown or inactive deck: {deck}")
    return found


def _catalog(deck):
    """Every active card of one deck keyed by slug, in the reading engine shape."""
    return {
        card.slug: {
            "id": card.slug,
            "deck": deck.slug,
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
        for card in DeckCard.objects.filter(deck=deck, active=True)
    }


def load(deck):
    """Read every active card of one deck; no cache."""
    deck = resolve(deck)
    data = _catalog(deck)
    if not data:
        raise DeckError(
            f"the deck {deck.slug} is empty: run "
            f"`manage.py seed_deck --deck {deck.slug}`"
        )
    return data


def card(deck, slug):
    """One card of one deck, in the catalog shape."""
    data = load(deck)
    try:
        return data[slug]
    except KeyError:
        raise DeckError(f"unknown or inactive card in {deck.slug}: {slug}")


def card_image_path(deck, slug):
    """The static path of a card image: `cards/<deck>/<slug>.webp`."""
    deck_slug = deck.slug if isinstance(deck, Deck) else deck
    return f"{IMAGE_ROOT}/{deck_slug}/{slug}.webp"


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


def draw(positions, deck, rng=None, exclude=()):
    """Draw one position list of one deck.

    Cards are unique inside a draw and never come from `exclude`, so a session
    can pass the ids it already used.
    """
    deck = resolve(deck)
    if isinstance(positions, str):
        positions = list(
            _resolve_spread(positions).positions.values_list("label", flat=True)
        )
    positions = list(positions)
    if not positions:
        raise DeckError("a draw needs at least one position")
    if rng is None:
        rng = random.SystemRandom()
    data = load(deck)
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


def draw_spread(spread, deck, question_index=None, exclude=(), rng=None):
    """Draw the whole spread, or only the positions of one question slot."""
    return draw(
        positions(spread, question_index),
        deck,
        rng=rng,
        exclude=exclude,
    )
