# Visual descriptions — implementation plan

Date: 2026-12-13
Spec: `docs/superpowers/specs/2026-12-13-visual-descriptions-design.md`

## P1 — Schema and seed plumbing

- Add `image_description` and `image_description_reversed` (`blank=True`) to
  `DeckCard`; expose both in `DeckCardAdmin.fieldsets`.
- Schema migration for the two fields, then a data migration following
  `0012_deck_other_person`: read `data/deck.json`, update only these fields
  by slug.
- Teach `seed_deck` the new keys (create/update lists and `validate_card`
  word bound 10–60); `check_deck` needs no change.
- Check: `manage.py makemigrations --check`, `manage.py migrate`,
  `manage.py check_deck --audit`, targeted deck tests.

## P2 — Generate and review the 156 descriptions

- Sample run with Claude Haiku 5.5 vision: 10 cards, upright + rotated 180°,
  including `mayor-18-luna` and `mayor-11-fuerza`. Prompt: describe only
  visible elements, 25–45 words, one sentence ending in a period.
- Review the sample against the `.webp` files. Only then run all 156.
- Write results into `data/deck.json` (new keys, existing content untouched).
- Check: word counts in bound for all 156; spot-check every description
  against its image before seeding.

## P3 — Runtime and prompt

- `deck.load()` exposes both fields.
- `build_messages`: insert `Lo visible: <description>` only when non-empty,
  guaranteeing a sentence terminator without duplicating punctuation; the
  meaning segment keeps today's unlabeled form. Compact mode unchanged.
- `_deck_copy` also compares the orientation's `image_description`.
- `agent.reading`: swap "primero la imagen y lo que sugiere" for "primero un
  elemento visible de la ilustración" (same word count) in
  `core/fixtures/prompts.json` and `core/fixtures/dev.json`; propagate with
  `sync_prompts --apply`. Update prompt tests if they pin the old phrase.
- Check: targeted tests (`test_reading`, `test_reading_guard`,
  `test_prompts`, `test_fixture`, deck tests), then full suite.

## P4 — Real eval

- `manage.py reading_eval --show` with the production model.
- Manual rubric: every reading names at least one visible element that
  matches its card; no invented colors or figures; guard at 0 issues.
- If the sample is weak, adjust descriptions or the opening rule before
  closing; do not add a judge agent or runtime vision in this phase.

## Out of scope

Client-facing card images, GoWA image sending, runtime vision, LLM judge.
