# Reading voice contract

Decided: 2026-12-09

Because: the reader sounded like a template. The old prompt asked for «no es X, es Y» and «termina con una frase que se sostenga sola», and the model leaked those instructions. The deck repeated the same compressed, aphoristic voice, and the engine had no client context, no verdict normalization and no output guard.

Decision:

- The reader is a voice, not a four-step method: the image, how it resonates with the client's topic, and a brief reflective practice. No method labels, no «no es X, es Y», no closing aphorism.
- The practice is internal and symbolic (write, name, pause, stay with the image), never a life plan of accounts, paperwork, agreements or decisions for someone else. In binary readings the verdict is integrated into the first bubble with the topic and image, never alone or last. Bubbles carry no markdown characters.
- The conditional idea of «si nada cambia» lives only in the last position of the amor reading, expressed with the reader's own words, never as the literal phrase.
- The persona keeps the 1–3 sentence format for the sale; the reading format and length belong to the product.
- The reading receives client facts (name, product, situation, summary), sanitizes the history, normalizes verdict aliases and checks the output with `reading_guard`.
- `reading.read` retries up to three times on every guard code (deck copy, formulas, labels, wrong length, professional advice, third-party feelings, gender, coverage, bubbles or verdict), feeds the concrete issues back, regenerates with keywords when the model copies the deck, and keeps the candidate with fewer hard issues and a closer length.
- `reading.examples` carries 3 good readings and 2 anti-examples.
- Lengths: binary 70–100 words and 3–4 bubbles; questions 80–120 and 2–3; narrative 350–450 and 5–6; the time block 120–180 and 3. The guard allows a 3-word grace.
- Professional limits: no financial, legal or medical advice; give the card's tendency and send the client to a professional. No third-party feelings.
- `reading_eval` is the quality gate. The p7 real eval left `deck_copy`, `length` and `no_es_x_es_y` as open debt; p8 closed them with a clean 11-reading run (0 issues). The A/B gave the new reader 9/10 (90 %) over the old one.

Consequence: the prompt catalog, the examples, the guard, the eval command and the deck text all follow this contract.
