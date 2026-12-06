# Deck and spreads as admin-managed rows

Decided: 2026-12-06

Because: the deck and layouts lived in code (`deck.SHAPES`, `catalog.SERVICES`) plus a JSON fixture,
so edits needed a deploy and `Product.cards_main/cards_other` could drift from the layout.

Alternatives: keep the JSON as runtime source; a `Deck` model for several decks; a fixed spread enum.

Consequence: one deck; `DeckCard`, `Spread`, `SpreadPosition` live in Postgres and are managed in the
admin, deactivated never deleted, `slug` immutable (`Reading.cards` snapshots it). `Spread.kind`
(`questions`/`binary`/`narrative`) drives the reading path; `Product.spread` must match that kind
and the slots (`Product.questions` = highest question slot), and `cards_main/cards_other` are gone.
`catalog.py` and `deck.SHAPES` are deleted; `data/deck.json` is seed/fixture only, read by the data
migration and `seed_deck`.
