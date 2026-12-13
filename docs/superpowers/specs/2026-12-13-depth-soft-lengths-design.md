# Depth, soft lengths and no referrals in readings — design

Date: 2026-12-13
Status: approved direction, pending implementation plan
Builds on: `2026-12-13-plain-voice-design.md`

## Problem

Readings are now plain, but they feel short and thin, and they keep
derailing into professional referrals. Three causes:

1. The good examples sit near the bottom of each length range, so models
   learn brevity; the prompt also asks for one visible element only, which
   leaves little to interpret before the gloss.
2. Length ranges are hard rules enforced by the guard, so "more
   interpretation" always risks a repair loop instead of simply writing
   more when the card gives more.
3. Referrals come from three reinforcing layers: the persona loaded into
   every reading system prompt ("Salud: médico primero… Legal: abogado.
   Financiero: no predigo pagos…"), the closing order in `agent.reading`
   ("deriva a un profesional"), and a guard that deletes directive words,
   teaching the model that deriving is the safe completion whenever money,
   law or health appears.

## Decisions taken

- Lengths become orientation, not rules: the prompt suggests the usual
  ranges, the guard only stops extremes.
- Interpretation grows through a second visible detail, not through
  padding or higher caps everywhere.
- Readings never mention professionals. Hard prohibitions stay (no
  "firma/no firmes", "demanda", "toma… medicamento", no guaranteed legal,
  medical or financial outcomes). Referral outside readings — during the
  sale and in crisis or medical urgency — is unchanged.

## Soft lengths

Prompt orientation stays: binary 70–100 words, questions 80–120, time
block 120–180, narrative 350–450, with the usual per-bubble guidance
(~25 / ~40 / ~75). The text says plainly that the reading should be as
long as the interpretation warrants and not stretched when it does not.

`reading_guard.RANGES` becomes the wide safety band, and the 3-word grace
is removed because the band itself replaces it:

| Kind | Guard band (words) | Bubbles |
|---|---|---|
| binary | 40–140 | 2–5 |
| questions | 50–160 | 2–4 |
| time | 90–220 | 3 |
| narrative | 250–550 | 4–7 |

Inside the band nothing is flagged, repaired or penalized. `length` and
`bubbles` still exist for the extremes and still trigger the existing
targeted repair. Prompt-rule required terms keep the orientation numbers
so the suggested ranges stay in the instruction texts.

## Deeper card interpretation

`agent.reading` sequence becomes: plain visible sentence → a second visible
detail (color, gesture, object or background) and how the image moves →
plain-language gloss → one natural tendency. No closing task (already
decided), no repeating the client's facts beyond the topic anchor.

The three good examples are rewritten with varied lengths according to
what each card gives — one brief, one medium, one fuller — all showing
two visible details before the gloss, so length follows the card instead
of always running to the top of the range. The binary example keeps
topic + image + verdict phrase in its first bubble.

## No referrals inside readings

`agent.reading` loses "deriva a un profesional" and gains the explicit
reading-scoped rule: inside a reading, never derive to a professional —
no referral sentence, bubble or closing — and this overrides the persona
limits while reading. Crisis and medical urgency still stop and derive,
but that happens outside the reading flow (sale/persona), not inside a
generated reading.

The guard's `PROFESSIONAL` patterns do not change: directive words remain
flagged and sanitized exactly as today.

## Validation

- Guard tests updated to the wide bands; prompt tests updated to the new
  required terms; full suite green.
- Real `reading_eval --show`: 0 guard issues expected, judged by rubric
  instead of exact ranges — plain first sentences, a second visible
  detail developed, gloss understandable, uncertainty once, no closing
  task, no professional referral, no invented visible elements.
- Subagent simulations (next version) compared with v5 under the same
  rubric.

## Out of scope

Seller prompt restructuring (the persona stays as the sale voice),
client-facing images, runtime vision, judge agent, deck meaning rewrites.
