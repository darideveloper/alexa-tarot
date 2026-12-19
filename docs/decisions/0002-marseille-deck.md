# Marseille deck

Decided: 2026-12-05

Because: the required reference is the Tarot de Marseille, not Rider-Waite-Smith. The shipped deck
was built as RWS: the 56 minors read RWS scenes and six majors carried RWS names and numbers
(Hierofante V, Sacerdotisa II, Fuerza VIII, Justicia XI).

Supersedes: 0001-rws-deck-reversals.md. Reversals stay; the reference changes.

Alternatives: keep RWS; keep the RWS minors and rename the majors only.

Decision:

- The 22 majors are Marseille: El Loco (Mat, stored as 0), Bateleur I, Papisa II, Emperatriz III,
  Emperador IV, Papa V, Enamorado VI, Carro VII, Justicia VIII, Ermitaño IX, Rueda X, Fuerza XI,
  Colgado XII, El Arcano sin Nombre (La Muerte) XIII, Templanza XIV, Diablo XV, Torre XVI, Estrella
  XVII, Luna XVIII, Sol XIX, Juicio XX, Mundo XXI.
- The 56 minors carry no scene. They read number over suit: 1 semilla, 2 intercambio, 3 primera
  cosecha, 4 estabilidad, 5 crisis, 6 armonía, 7 pausa, 8 maestría, 9 culminación, 10 cierre;
  sota aprendiz, caballo impulso, reina dominio interior, rey dominio exterior; bastos voluntad,
  copas emoción, espadas mente, oros materia.
- Reversals stay at 50 %. The inversion is the same theme held back, exceeded or turned inward,
  never the upright crisis resolved.
- Every card carries `lean` and `reversed_lean` in `si`, `no`, `depende`, so a closed question has
  verdict material in either orientation. The lean is favorable to the outcome the client wants: a
  negative question flips the wording, not the lean. The model starts from the lean and writes the
  condition and the action; the lean is never the whole answer.
- Every card carries `other_meaning` and `other_reversed_meaning`, a third-person description of how
  the other person arrives. The "La otra persona" position reads only these fields, never the
  second-person text, so it cannot address the client from the other person's mouth.

Consequence:

- Six ids change: `mayor-01-mago` → `mayor-01-bateleur`, `mayor-02-sacerdotisa` →
  `mayor-02-papisa`, `mayor-05-hierofante` → `mayor-05-papa`, `mayor-06-enamorados` →
  `mayor-06-enamorado`, `mayor-08-fuerza` → `mayor-08-justicia`, `mayor-11-justicia` →
  `mayor-11-fuerza`.
- No reading is stored at the time of the change; the reading engine resolves each id through
  `deck.card`, so a missing id fails loudly.
- `core/services/deck.py` validates the leans and both third-person texts; `data/deck.json` is the
  content.

Update 2026-12-19: superseded in part by [0012-multi-deck.md](0012-multi-deck.md). Marsella is now one of two decks; the Rider-Waite-Smith deck lives alongside it and each agent chooses.
