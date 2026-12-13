# Depth, soft lengths and no referrals — implementation plan

Date: 2026-12-13
Spec: `docs/superpowers/specs/2026-12-13-depth-soft-lengths-design.md`

## P1 — Guard bands and prompt rules

- `reading_guard.RANGES` becomes binary (40, 140, 2, 5), questions
  (50, 160, 2, 4), time (90, 220, 3, 3), narrative (250, 550, 4, 7);
  remove `LENGTH_TOLERANCE` and its grace condition from `_length`.
- Update `test_reading_guard` length tests: inside-band readings pass,
  extremes still flag `length`/`bubbles`; keep the `time` block test
  against the new band.
- Check: `core.tests.test_reading_guard`, `core.tests.test_reading_eval`.

## P2 — Prompts: deeper interpretation, no referrals

- Rewrite `agent.reading` (raise its `PROMPT_RULES` cap from 200 to 240
  words; count the draft before propagating; no "cierra"/"máximo un"
  substrings): plain visible sentence → second visible detail and how
  the image moves → plain gloss → one natural tendency; remove
  "deriva a un profesional" and add the reading-scoped rule that this
  overrides persona limits while reading. Keep required-term wording
  ("elemento visible", "tendencia", "sin markdown") consistent with
  `PROMPT_RULES`; update required terms only if the new text drops them.
- Rewrite the 3 good `reading.examples` with varied lengths by card
  (brief, medium and fuller; two visible details, no closing task);
  keep the 2 anti-examples.
- Instructions: ranges become orientation ("normalmente…; no alargues si
  la interpretación no da para más"), per-bubble caps become guidance,
  endings stay tendency-only; binary keeps "La tendencia sale de la
  carta" + "favorable" and the orientation numbers.
- Propagate fixtures + `DEFAULTS` + `sync_prompts --apply`; sync local
  `Agent` fields from `dev.json`. Persona text itself is untouched.
- Update pinning tests (`test_prompts`, `test_fixture`, `test_reading`
  parts list if wording changed).
- Update docs to the soft-band contract: ADR 0010 lengths/grace line,
  `docs/records/spec.md` lengths, `docs/arquitectura-actual.md` formato
  row, and the stale "práctica reflexiva" mechanic in
  `docs/plan-arquitectura.md`.
- Check: targeted prompt/reading tests, then full suite.

## P3 — Real eval and simulations

- `reading_eval --show`: expect 0 guard issues; judge by rubric (plain
  openings, second detail developed, gloss clear, uncertainty once,
  no task, no invented elements). Any professional referral inside a
  reading is an explicit rubric failure, not an observation.
- Subagent simulations (next version) on the v5 cards for comparison;
  validate with `reading_guard` and fix literal copies/formulas the way
  the engine would.
- Note in the close report: production deploy still needs manual
  `sync_prompts --apply` after `migrate`.

## Out of scope

Deck meaning rewrites, seller restructure, client images, runtime
vision, judge agent.
