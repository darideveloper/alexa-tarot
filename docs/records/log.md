# Log

## tarot-deck — 2026-12-05
Shipped: 78 RWS cards in `data/deck.json`, the five draw shapes and `manage.py deck`/`draw`; 69 tests, review pass (self-reviewed, local).
Decided: docs/decisions/0001-rws-deck-reversals.md
Follow-up: #16411

## reading-core-terminal — 2026-12-05
Shipped: terminal reading core: OpenRouter client, three-kind reading engine and `manage.py chat`; 81 tests.
Follow-up: #16484

## reading-service-flows — 2026-12-05
Shipped: five service flows in `manage.py chat`: code catalog, per-question draw with exclusion, session history, Marseille lean/voice/lengths, reasoning-off transport and tolerant parser; 98 tests.

## deck-admin — 2026-12-06
Shipped: deck and five spreads editable in the admin: `DeckCard`/`Spread`/`SpreadPosition` and `Product.spread` from the data migration, `catalog.py`/`SHAPES` retired, `data/deck.json` seed-only; 150 tests green (admin + DB deck).
Decided: docs/decisions/0004-deck-admin.md
