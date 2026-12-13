# Plain voice readings — design

Date: 2026-12-13
Status: approved direction, pending implementation plan
Builds on: `2026-12-13-visual-descriptions-design.md` (canonical descriptions)

## Problem

Readings still sound abstract and cryptic. Three causes, in order of impact:

1. Visual descriptions are noun lists without verbs or relations, so the
   reader can only stitch metaphors from them.
2. Deck meanings are compressed aphorisms ("La pausa es evaluación. Evalúa
   con datos."), and the reader paraphrases them in the same tone.
3. The prompt forces a reflective practice close and the good examples all
   end in homework ("escribe qué emoción aparece…"), so the model learns to
   close every reading with an internal exercise. Stacked hedges on every
   sentence ("a mí me suena", "puede ser") add fog on top.

Desired voice, from the user's own rewrite: a plain sentence naming what is
seen, a plain-language gloss of what it means, uncertainty stated once as a
natural tendency, and no task or advice at the end. Fidelity to deck text is
secondary; the visible anchor is what must stay true.

## Decisions taken

- Close in tendency: no mandatory reflective practice, no homework verbs as
  the closing move.
- Regenerate the visual descriptions as simple complete sentences (one
  offline Haiku pass, sample gate first), instead of asking the prompt to
  convert today's lists.
- Uncertainty is natural and varied ("se inclina a…", "no se ve claro"),
  not a fixed "un tal vez" formula. Binary verdicts stay explicit phrases
  in the first bubble.

## Prompt contract (agent.reading)

Per card, the sequence becomes:

1. A plain sentence with a verb naming a visible element and its relation
   ("veo discos verdes con flores amarillas alrededor de un tallo").
2. A plain-language gloss ("esto quiere decir que…", "habla de…") in
   everyday words a non-tarot reader understands without decoding metaphor.
3. One natural tendency for the reading as a whole, then stop. No practice,
   no homework, no plan of life.

Hard limits stay as they are (no markdown characters, no invented facts,
no repeating deck phrases verbatim, professional limits). Inner states of
the client still take possibility language, but at most one hedge per
bubble; the card's gloss itself may be stated directly.

Propagation is explicit because `agent.reading` has no `DEFAULTS` entry:
edit `core/fixtures/prompts.json` and `core/fixtures/dev.json`, then run
`sync_prompts --apply` on each database (a manual deploy step — `start.sh`
only migrates). Runtime prefers the active `Prompt` row;
`Agent.reading_prompt` is the fallback seeded from `dev.json` on fresh
installs. The `seed_agent` fallback constant gets the same plain-voice
wording so a missing fixture cannot resurrect the old contract. Draft
wording must also avoid the rule's forbidden substrings "cierra" and
"máximo un" (including inside longer words); the hedge budget is phrased
without them.

## Examples and instructions

The three good examples in `reading.examples` are rewritten in this voice:
plain visible sentence, plain gloss, natural tendency, no closing exercise.
The binary example keeps theme + image + verdict phrase ("no por ahora")
integrated in its first bubble.

`reading.instructions.binary`, `.questions` and `.narrative` lose every
"termina con una práctica reflexiva…" ending and instead end on the
tendency already stated. Lengths, per-bubble caps and the integrated
first-bubble verdict do not change.

## Visual descriptions, second generation

Same fields (`image_description`, `image_description_reversed`), same
tables, new text format: one complete simple sentence with a verb,
25–38 words target, ending in a period, naming figures, colors, objects,
gestures and background in plain words. No lists, no labels/numerals.

Generation repeats the approved pipeline: sample of 10 cards upright and
rotated, reviewed against the `.webp` files, then all 156. Haiku vision
with reasoning disabled, as already proven locally. Output lands in
`data/deck.json`. A fresh database receives the new sentences already in
`0019` (its `RunPython` reads the fixture); already-migrated databases
receive them from a new data migration (`0020`, update-by-slug following
`0012_deck_other_person`). `seed_deck --force` is not used for this.

## Runtime and guard

No runtime changes beyond today's visual segment: `build_messages` already
inserts `Lo visible: …` with a guaranteed terminator, and `_deck_copy`
already compares against the descriptions. No new prompt keys, no judge
agent, no per-reading vision.

## Validation

- Updated prompt/reading tests (no "práctica reflexiva" contract remains),
  full suite green.
- Real `reading_eval --show` at 0 guard issues.
- Fresh subagent simulations compared with v3: manual rubric — first
  sentence plain and literal, gloss understandable without tarot knowledge,
  uncertainty stated once naturally, no closing task, no invented visible
  elements.

## Out of scope

Rewriting the 78 deck meanings (the prompt now treats them as support, not
script), client-facing images, runtime vision, LLM judge.
