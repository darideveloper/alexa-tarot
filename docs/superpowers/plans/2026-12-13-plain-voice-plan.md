# Plain voice readings — implementation plan

Date: 2026-12-13
Spec: `docs/superpowers/specs/2026-12-13-plain-voice-design.md`

## P1 — Regenerate visual descriptions as simple sentences

- One-off Haiku vision script at `/tmp/opencode/gen_visual_sentences.py`
  (reasoning disabled, not committed): sample of 10 cards, upright +
  rotated 180°, prompt asks for one simple complete sentence, max ~38
  words, plain words, ending in a period; batch output to
  `/tmp/opencode/visual-sentences.json`.
- Review the sample against the `.webp` files; fix format bugs (leaked
  self-corrections, word overflow over the 10–60 seed bound) in the batch
  output before the full 156 run — cleaning leaked reasoning text is part
  of the merge step, not a manual afterthought.
- Merge the batch into `data/deck.json` (`image_description`,
  `image_description_reversed` only, inserted after `reversed_keywords`),
  asserting every text is a single line ending in `.`/`!`/`?` within
  10–60 words (the automated bound; the one-sentence-with-verb format is
  enforced by the sample/full review, not by a test).
- New data migration `0020` (update-by-slug from `deck.json`, pattern
  0012, depends on `0019`) for already-migrated databases — a fresh one
  already receives the new texts from `0019`'s fill; run `migrate`
  locally and verify 78/78 populated.
- Check: `manage.py check_deck --audit`, deck quality tests.

## P2 — Prompt contract and examples

- Rewrite `agent.reading`: visible sentence → plain gloss → one natural
  tendency, no closing practice; hedge budget of one per bubble.
- Rewrite the 3 good `reading.examples` in that voice (binary keeps
  integrated verdict phrase); keep the 2 anti-examples.
- Remove reflective-practice endings from `reading.instructions.binary`,
  `.questions` and `.narrative`. The new binary text keeps the exact
  phrases "La tendencia sale de la carta" and "favorable" plus the
  `3-4 burbujas` / `70-100` ranges, so
  `test_binary_starts_from_the_lean` keeps passing unchanged. Draft
  wording avoids the forbidden substrings "cierra" and "máximo un"
  (including inside longer words; the hedge budget is phrased as "una
  sola cautela por burbuja").
- Update `PROMPT_RULES` in `core/services/prompts.py`: replace the required
  term "práctica reflexiva" (`agent.reading`) and "práctica" (binary,
  questions) with "tendencia", which every new text contains; without this
  `validate_prompt` and `sync_prompts` reject the new texts. Draft
  `agent.reading` first and confirm it stays within its 200-word cap
  (currently 188) before propagating.
- Propagate: `core/fixtures/prompts.json` + `core/fixtures/dev.json` for
  `agent.reading` (it has no `DEFAULTS` entry; runtime prefers the active
  `Prompt` row), `DEFAULTS` in `core/services/prompts.py` for instructions
  and examples, then `sync_prompts --apply` on the local DB. Production
  note: `start.sh` only migrates, so applying prompts there stays a manual
  release step. Also align the `seed_agent` fallback `READING_PROMPT` to
  the same plain voice (short, still distinct from the fixture) and sync
  the local `Agent` fields from `dev.json`.
- Update tests that pin the old contract: `práctica reflexiva` →
  `tendencia` in `test_prompts.py` and `test_fixture.py` (keeping
  "elemento visible" in the fixture test by using that exact phrase in the
  new text), and the parts list in
  `test_reading.py::test_binary_asks_for_verdict_topic_and_practice`.
- Check: targeted prompt/reading tests, then full suite.

## P3 — Real eval and simulations

- `reading_eval --show` (production model): guard at 0 issues.
- Manual rubric on the eval output: plain first sentence, understandable
  gloss, single natural uncertainty, no closing task, no invented visible
  elements.
- Subagent simulations (v4) with the same cards as v3 for comparison;
  validate with `reading_guard` and fix literal copies/formulas in the
  transcripts the same way the engine would.

## Out of scope

Deck meaning rewrites, client images, runtime vision, judge agent.
