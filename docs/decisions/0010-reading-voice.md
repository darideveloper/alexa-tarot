# Reading voice contract

Decided: 2026-12-09

Because: the reader sounded like a template. The old prompt asked for «no es X, es Y» and «termina con una frase que se sostenga sola», and the model leaked those instructions. The deck repeated the same compressed, aphoristic voice, and the engine had no client context, no verdict normalization and no output guard.

Decision:

- The reader is a voice, not a four-step method: a plain sentence naming what is visible, a second visible detail and how the image moves, a plain-language gloss, and one natural tendency. No method labels, no «no es X, es Y», no closing aphorism, no closing task.
- The reading ends in the tendency itself — never a life plan of accounts, paperwork, agreements or decisions for someone else, and never a referral to a professional inside the reading. In binary readings the verdict is stated in words somewhere in the reading, integrated with the topic or the image and never left implicit; it no longer has to sit in the first bubble. Bubbles carry no markdown characters.
- The conditional idea of «si nada cambia» lives only in the last position of the amor reading, expressed with the reader's own words, never as the literal phrase.
- The persona keeps the 1–3 sentence format for the sale; the reading format and length belong to the product.
- The reading receives client facts (name, product, situation, summary), sanitizes the history, normalizes verdict aliases and checks the output with `reading_guard`.
- `reading.read` retries up to three times on every guard code (deck copy, formulas, labels, wrong length, professional advice, third-party feelings, gender, coverage, bubbles or verdict), feeds the concrete issues back, regenerates with keywords when the model copies the deck, and keeps the candidate with fewer hard issues and a closer length.
- `reading.examples` carries 3 good readings and 2 anti-examples.
- Lengths are orientation, not rules: binary usually 70–100 words and 3–4 bubbles; questions 80–120 and 2–3; narrative 350–450 and 5–6; the time block 120–180 and 3. The guard only stops wide-band extremes (binary 40–140/2–5, questions 50–160/2–4, time 90–220/3, narrative 250–550/4–7) with no grace margin.
- Professional limits: no financial, legal or medical advice and no directive words (firma/firmes, demanda, medication), guarded as before; readings never refer the client to a professional — referral lives in the sale and in crisis handling only. No third-party feelings.
- `reading_eval` is the quality gate. The p7 real eval left `deck_copy`, `length` and `no_es_x_es_y` as open debt; p8 closed them with a clean 11-reading run (0 issues). The A/B gave the new reader 9/10 (90 %) over the old one.

Consequence: the prompt catalog, the examples, the guard, the eval command and the deck text all follow this contract.

Update 2026-12-13: the time block does not carry its 120–180/3 orientation in
`reading.instructions.time`; `read()` adds the questions instruction plus the time instruction, and
the guard accepts 90–220/3. Aligning the time prompt with this decision is still open; the current
behavior is recorded in the current behavior is recorded in `docs/arquitectura-actual.md`.
