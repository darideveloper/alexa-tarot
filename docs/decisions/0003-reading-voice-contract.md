# Reading voice per position

Decided: 2026-12-05

Because: the reading engine (`core/services/reading.py`) receives the drawn cards with their position.
The deck is written in the second person and the love spread has a "La otra persona" position;
without a written rule the model speaks from the other person's mouth or asserts what they think.

Decision:

- The self positions keep the deck's second person: la situación, pasado, presente, futuro,
  respuesta, Tú en la relación, El vínculo, Lo que no estás viendo, El consejo, Hacia dónde va.
- "La otra persona" is third person and descriptive: it reads `other_meaning` or
  `other_reversed_meaning` (never the second-person text) and describes how the other person
  arrives, never what they feel, think, hide or will do.
- Tense follows the position. The deck is written in the present; pasado and futuro are the model's
  translation. "Hacia dónde va" is conditional — "si nada cambia" — and never a sentence.
- A closed question gets four parts: veredicto → carta y porqué → condición → acción. The verdict is
  one of sí, no por ahora, todavía no, depende de ti. The card's `lean` (upright) or `reversed_lean`
  (inverted) is the starting point; it is favorable to the outcome the client wants, and a negative
  question flips the wording, not the lean. The model words the condition and the action.
- The long consulta maps its main question to the three-card arc (pasado, presente, futuro) and the
  other four questions to the four answer cards.

Consequence: `core/services/reading.py` carries these rules; `data/deck.json` carries the
third-person text; readings are redacted, never assembled verbatim.
