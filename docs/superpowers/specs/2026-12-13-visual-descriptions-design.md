# Visual card descriptions — design

Date: 2026-12-13
Status: approved direction, pending implementation plan

## Problem

Readings sound anchored to the client's situation because that is the only
concrete material the reader receives: name, position, orientation, an abstract
meaning and a lean. The model therefore opens from the client's facts and
invents generic imagery. Real tarot readings start from the illustration:
colors, figures, gestures, objects and background of the card in front of the
reader.

## Decisions already taken

- Objective: the agent interprets what is visible. Sending images to the
  client is out of this phase.
- Runtime path: canonical visual descriptions written once, passed as text.
  No vision calls per reading and none in retries.
- Storage: two new fields on `DeckCard`, editable in the admin like the
  meanings.
- Generation: one offline pass with a vision model (Claude Haiku 5.5),
  reviewed against the image files before seeding.

## Data model

Two text fields on `DeckCard`, both `blank=True` and never `null` (same
convention as the existing meaning fields):

- `image_description` — visible elements upright ("descripción visible").
- `image_description_reversed` — visible elements when the card is upside down
  ("descripción visible invertida").

Each description is 25–45 words and names only what can be seen: figures,
colors, objects, gestures, background, and the numeral or label when legible.
No interpretation, no resemblance to the client's life, no invented detail.
The reversed text describes the rotated image (what ends up near the top,
what hangs or falls), not a paraphrase of the upright one.

`data/deck.json` gains the same two keys per card. Rollout does **not** rely on
`seed_deck --force`, which rewrites `active` and recreates spread positions.
Instead: one schema migration adds both fields, and a following data migration
reads `data/deck.json` and updates only these two fields by slug, following
the update-by-slug pattern of `0012_deck_other_person` (`0010_seed_deck` only
creates rows, which covers the fresh-database path). That covers a fresh database (0010 creates the rows,
the later migrations fill them) and the current one (migrate fills them), and
`start.sh` needs no change because it already runs `migrate`. `seed_deck`
still learns the new keys for manual reseeds, with the usual warning that
`--force` rewrites active flags and spreads. `deck.load()` exposes both fields
next to `keywords` and the meanings, and `DeckCardAdmin.fieldsets` gains both
so the operator can edit them. Length is enforced where text enters the
system: generation targets 25–45 words, `seed_deck.validate_card` accepts
10–60, and the deck quality tests assert the same bound on the fixture;
`DeckCard.clean` is left untouched.

## Generation pipeline (one time, offline)

1. Sample first: 10 cards upright and reversed, including `mayor-18-luna`,
   `mayor-11-fuerza` and one complex court card. The sample is reviewed
   against the `.webp` files; only if the format holds does the full run go.
2. Full run: Claude Haiku 5.5 receives each `static/cards/<slug>.webp` and a
   rotated 180° copy, with a constrained prompt: describe only visible
   elements, 25–45 words, no interpretation.
3. The rotated copies are produced by a one-off local script; no new runtime
   dependency is added to the project for this.
4. Reviewed output lands in `data/deck.json` and reaches databases through
   the data migration above, not through `seed_deck --force`. Cost basis
   (OpenRouter list prices for Claude Haiku 5.5: $0.10 per 1M input tokens,
   $0.50 per 1M output): a measured 360×680 card cost 236 prompt tokens total
   on the current model. Even with a pessimistic 1,300 input tokens per
   image, 156 images are 202,800 input tokens ≈ $0.020, plus ~100 output
   tokens each ≈ $0.008 — about $0.03 in total. Budget $1 and stop if the
   sample run exceeds it.

## Runtime

`build_messages` adds one line per card in this shape:

```
- La Luna (respuesta, invertida): Lo visible: <image_description_reversed>
  <meaning with the action sentence stripped, as today> Tendencia: no.
```

The meaning keeps today's unlabeled form and its own final period; the code
adds no punctuation after it. The description segment guarantees its own
terminator instead: generation asks for one complete sentence ending in a
period, and `build_messages` appends a period only when the stored text does
not already end in `.`, `!` or `?`, so neither a list-style description nor a
well-formed one can run on into the meaning or double the punctuation. Client facts stay as a short anchor — today
callers pass name, product, situation and summary (`birthdate` is supported
by `_client_lines` but no caller sends it yet) — and are never the opening
material. When a description is empty (a card created in the admin, or the
schema migration applied without the data migration) the `Lo visible:`
segment is omitted entirely and the line is exactly today's form. A database
missing the columns cannot produce empty strings: the query fails, and
`start.sh` runs `migrate` before serving, so that state is unreachable in
practice.

Copy detection grows with the data: `_deck_copy` also compares against the
orientation's `image_description`, so lifting 12+ words of a description is
flagged like lifting a meaning. Only the `deck_copy` retry goes compact:
card lines then carry keywords only when the card has them (otherwise the
stripped meaning, as today) and no visual text — although the fresh-repair
prompt still quotes the copied n-gram as the do-not-repeat target (current
code behavior; the existing test asserts the compact line and the repair
heading, not the quoted evidence). Every other retry resends the full
messages.

## Prompt change (one rule, zero net words)

`agent.reading` sits at 188 of its 200-word cap, and it already opens with
"primero la imagen y lo que sugiere". The change swaps that phrase for
"primero un elemento visible de la ilustración" (seven words for seven), so
the opening image must be a concrete element of the drawing before it is
linked to the client's topic. Propagation is explicit: edit
`core/fixtures/prompts.json` and `core/fixtures/dev.json`, then
`sync_prompts --apply` for the `Prompt` row that runtime prefers; editing
`DEFAULTS` alone would not reach a live database because `agent.reading` has
no entry there. Everything else (reflective practice close, integrated
binary verdict in the first bubble, no markdown characters, professional
limits) stays as it is. No new prompt keys, no judge agent.

## Validation

- Full suite green, including new checks that both fields are present for all
  78 cards and that non-empty descriptions respect the length bound.
- `check_deck --audit` unchanged: 78 cards, 0 missing images.
- Real eval `reading_eval --show` with the production model: guard at 0
  issues, plus a manual rubric pass confirming each reading names at least
  one visible element that matches its card and invents no colors or figures.

## Out of scope

- Sending any image to the client (collage, photo or single cards) and the
  GoWA image-sending work that requires.
- Vision calls at runtime, per-reading descriptions, or an LLM judge.

## Risks

- Haiku may misread archaic Lequart details (faces, animals, small objects);
  the sample gate exists to catch the pattern before the full run, and the
  admin fields stay editable afterwards.
- Longer card lines increase prompt size by roughly 30 words per card; for
  the 6-card love reading that is acceptable next to the 350–450 word output
  budget. Only the `deck_copy` retry goes compact (keywords, no visual
  text); other retries resend the full line, which the targeted repair
  prompt already handles for length and formula issues.
