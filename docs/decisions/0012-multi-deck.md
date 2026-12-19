# Two decks

Decided: 2026-12-19

Because: the deck lived in a single table with a globally unique card slug, so a second deck could not
share a name (`mayor-00-loco`) and a stored reading could not say which deck it was read with. The
project needed the Rider-Waite-Smith deck alongside the existing Marsella one, chosen per agent.

Decision:

- A `Deck` row owns its cards: `slug` (natural key), `name`, `description`, `active`. Two rows,
  `marsella` and `rws`; deactivated, never deleted.
- `DeckCard.deck` is a `PROTECT` FK and the card slug is unique inside its deck
  (`UniqueConstraint(deck, slug)`), so both decks carry `mayor-00-loco`.
- `Agent.deck` chooses the deck for that agent; `Reading.deck` records the deck a reading was read
  with, so its images and meanings stay unambiguous.
- The five spreads and the products stay global: they are layouts and offers, not cards.
- RWS keeps its canonical slugs (`mayor-08-fuerza`, `mayor-11-justicia`, `mayor-01-mago`,
  `mayor-02-sacerdotisa`, `mayor-05-hierofante`); Fuerza is 8 and Justicia is 11, as in that deck.
- Each deck has its own text contract: Marsella closes each meaning with a concrete action (15–50
  words); RWS adapts the classic meaning with no forced action (20–60 words). Both forbid «no es X,
  es Y» and inner states in `other_*`; `test_deck_quality` validates each deck with its own rule.
- Voice examples are per deck (`reading.examples.marsella`, `reading.examples.rws`); the other voice
  prompts stay shared.
- Images move to `static/cards/<deck>/<slug>.webp`; one helper, `deck.card_image_path(deck, slug)`,
  builds the path everywhere.

Consequence: `Deck` and the three deck keys arrive in migrations 0024 and 0025, the 78 RWS cards in
0026 and the default deck in 0027. `seed_deck` and `check_deck` take `--deck`, the admin gains
**Mazo > Barajas**, and the laboratory selects the agent, whose deck decides the draw. This supersedes
ADRs 0002 and 0011 only where they assumed a single deck.
