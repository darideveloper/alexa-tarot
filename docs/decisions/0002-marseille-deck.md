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
  Colgado XII, Muerte XIII, Templanza XIV, Diablo XV, Torre XVI, Estrella XVII, Luna XVIII,
  Sol XIX, Juicio XX, Mundo XXI.
- The 56 minors carry no scene. They read number over suit: 1 semilla, 2 intercambio, 3 primera
  cosecha, 4 estabilidad, 5 crisis, 6 armonía, 7 pausa, 8 maestría, 9 culminación, 10 cierre;
  sota aprendiz, caballo impulso, reina dominio interior, rey dominio exterior; bastos voluntad,
  copas emoción, espadas mente, oros materia.
- Reversals stay at 50 %. The inversion is the same theme held back, exceeded or turned inward,
  never the upright crisis resolved.
- Every card carries `lean` and `reversed_lean` in `si`, `no`, `depende`, so a closed question has
  verdict material in either orientation. The model starts from the lean and writes the condition
  and the action; the lean is never the whole answer.

Consequence:

- Six ids change: `mayor-01-mago` → `mayor-01-bateleur`, `mayor-02-sacerdotisa` →
  `mayor-02-papisa`, `mayor-05-hierofante` → `mayor-05-papa`, `mayor-06-enamorados` →
  `mayor-06-enamorado`, `mayor-08-fuerza` → `mayor-08-justicia`, `mayor-11-justicia` →
  `mayor-11-fuerza`.
- No stored reading embeds a card id: the reading engine is not built.
- `core/services/deck.py` validates both leans; `data/deck.json` is the content.
