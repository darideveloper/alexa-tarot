# RWS deck with reversals

Decided: 2026-12-05

Because: the readings need the real deck material, and the spec's "no reversals" left half of each
card unread; Mexico reads inversions.

Alternatives: upright only; Marseille; Egyptian Kier.

Consequence: `data/deck.json` carries keywords and meaning for both directions, `draw` flips each
card from the rng, and the reading engine must send the orientation to the model.
