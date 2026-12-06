# Reading voice per position

Decided: 2026-12-05

Because: the reading engine (#16411) receives the drawn cards with their position. The deck is
written in the second person and the love spread has a "La otra persona" position; without a written
rule the model speaks from the other person's mouth or asserts what they think.

Decision:

- The self positions keep the deck's second person: la situación, pasado, presente, futuro,
  respuesta, Tú en la relación, El vínculo, Lo que no estás viendo, El consejo, Hacia dónde va.
- "La otra persona" is third person and descriptive: what the card shows about how they arrive,
  never a claim about what they feel, think, hide or will do. The model writes from the card's
  material, not from the client's hope.
- Tense follows the position. The deck is written in the present; pasado and futuro are the model's
  translation. "Hacia dónde va" is conditional — "si nada cambia" — and never a sentence.
- A closed question gets four parts: veredicto → carta y porqué → condición → acción. The verdict is
  one of sí, no por ahora, todavía no, depende de ti. The card's `lean` (upright) or `reversed_lean`
  (inverted) is the starting point; the model words the condition and the action.

Consequence: #16411 carries these rules in its reading prompt; the deck needs no third-person or
past/future text. Readings are redacted, never assembled verbatim.
