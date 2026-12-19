# Marseille deck only

Decided: 2026-12-09

Because: the user wants one Marseille deck, coherent in names, text and images. The deck was already Marseille Lequart, but the text was aphoristic and the labels did not always match the app names.

Decision:

- Keep the 78 Marseille cards and the Lequart images; do not switch to Rider-Waite-Smith.
- Rewrite the 78 cards in their four text fields: no «no es X, es Y», `other_*` describes how the other person arrives without inner states, `meaning` and `reversed_meaning` close with a concrete action, 15–50 words per field.
- II and V keep the Lequart labels: «Junon (La Papisa)» and «Júpiter (El Papa)». The standard Marseille names stay in parentheses.
- XVI keeps «La Torre»; «La Maison Dieu» is accepted as a translation of the same card.
- `check_deck --audit` verifies the 78 images and the labels; the three Lequart variants are accepted and reported, not treated as open issues.
- The audit lives in `docs/records/evidence/marseille-audit.md`.

Consequence: `data/deck.json`, the seed and the deck quality test follow this. The image files are unchanged.

Update 2026-12-19: the single-deck part is superseded by [0012-multi-deck.md](0012-multi-deck.md). The Rider-Waite-Smith 1909 deck is added; Marsella keeps its Lequart cards and text.
