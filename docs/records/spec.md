# Spec — lexa-tarot (working plan)

Updated: 2026-12-25

This file is the order of work. It supersedes the phase order in
`docs/plan-arquitectura.md` section 21; the rest of that document (catalog, data model,
pipeline, deck, realism, security) still holds. If the two disagree on sequence,
this file wins.

## Delivery order

| # | Card | Depends on | Outcome |
|---|---|---|---|
| 1 | `tarot-deck` | — | 78 Marseille cards in `data/deck.json`, the five draw shapes and the inspection commands |
| 2 | `core-reading-terminal` | 1 | A question returns a real reading in the terminal, fake or real model |
| 2b | `deck-admin` | 1, 2 | 78 cards and 5 spreads editable in the admin; each Product points at its spread; draw by question |
| 3 | `agent-persona-crisis` | — | The tarotista has a name, a voice and a crisis protocol |
| 4 | `una-pregunta-whatsapp` | 2, 3 | A stranger buys the $45 one-card reading, on a real number |
| 5 | `paid-consulta` | 4 | Mark paid from the terminal and deliver three coherent questions in 24 h |
| 6 | `other-products` | 5 | Binary, long consulta and love narrative as configuration |
| 7 | `dashboard-operation` | 5 | A day runs with no terminal |
| 8 | `ops-alerts` | 5 | Unstarted sessions and failed sends reach your phone |

Cards 6, 7 and 8 are peers; 1 → 2 → 2b → 4 → 5 is a hard chain, with persona (3) in parallel.
Card 2b (`deck-admin`, #16493) replaces the code-level service catalog of `reading-service-flows`
(#16484, merged in `6c95016`); see `docs/records/plan-deck-admin.md`.

## Decisions taken on 2026-12-05

- Incremental, inside-out: the value core first, then channel, money, products,
  dashboard, ops. Each card is demonstrable on its own.
- The deck is 78 Marseille Spanish cards, upright and reversed, in `data/deck.json` with stable ids after the Marseille rebuild (ADR 0002); `tarot-deck` ships it before the reading core.
- The free sample goes first: 1 question, 1 card, free once per phone forever.
- No money until the paid consulta card; the sample carries the first vertical slice.
- The dashboard is ignored until its card. Every operator action exists as a
  `manage.py` command first, and the admin calls the same service function later.
- The reading core is DB-free: `manage.py chat` prints bubbles and stores nothing.
  Persistence of a `Reading` starts with the delivery cards.
- `OPENROUTER_API_KEY` arrives before the reading core card; the key is added to
  settings and both env examples in that same card.
- Persona: three drafted candidates in Spanish, the owner picks one, and the owner
  picks the disclosure policy. No default guess.

### Decisions taken on 2026-12-05 for `deck-admin`

- One deck for the whole system; cards and spreads move from `data/deck.json` and `SHAPES`
  into the database and are managed from the admin.
- Keywords are comma-separated text fields, not raw JSON.
- The free sample is a `Spread` flagged `is_sample` (partial unique), not a special product.
- `Product.cards_main` / `cards_other` are dropped; `SpreadPosition` is the only source of
  card counts and positions.
- Cards and spreads are deactivated, never deleted; `slug` is immutable.
- Initial content comes from a data migration; `seed_deck` is manual and never runs on deploy.
- No draw simulator in the admin; `manage.py draw` stays the inspection tool.
- Plan first: `docs/records/plan-deck-admin.md`.

## Decisions taken on 2026-12-06

- The deck carries `other_meaning` / `other_reversed_meaning`; the reading engine reads that field
  for "La otra persona" and treats the lean as favorable to the outcome the client wants (ADR 0002,
  0003).
- `Mazo > Laboratorio` draws, chats and saves `Reading` rows with `conversation=NULL`; the agent is
  Lexa, seeded by `seed_agent`, and card previews and `Mazo > Posiciones` are read-only views
  (ADR 0006).
- Consulta and larga read a no-question time block (past/present/future) before the questions and
  one card per question: 6 and 8 cards (ADR 0007).
- `core` stays one Django app; models live in `core/models/` by domain, channel adapters in
  `core/channels/`, tests in `core/tests/`, and the reading engine receives the deck catalog once per
  session.

## Decisions taken on 2026-12-07

- Lexa: persona de seis secciones, voz anclada a las cartas, límites de salud/legal/ilegal/terceros/
  crisis y divulgación `none` con negación explícita; `core/fixtures/dev.json` es la fuente de los
  prompts y `seed_agent` no sobrescribe un agente existente.

## Decisions taken on 2026-12-08

- Admin-first: `Prompt` en la DB es la fuente en runtime para persona, lectura, instrucciones,
  voces y tiempo; `Agent.persona_prompt` / `reading_prompt` quedan como respaldo y el fixture
  como seed/snapshot. La frase anterior “el fixture es la fuente” queda superseded.
- `Prompt` + `PromptVersion` editan, validan y versionan todos los prompts en
  `Configuración > Prompts`; la acción de restaurar copia una versión al prompt. El admin de
  Agentes es un atajo editable: lee y escribe el mismo `Prompt`; el historial vive en Prompts.
- `dump_prompts` exporta `core/fixtures/prompts.json`; `sync_prompts` es dry-run por defecto y
  `--apply` valida, crea/actualiza y versiona. Producción: dev → sync; urgencias en el admin
  de prod con backup.
- #16412 absorbe la plataforma de prompts; #16503 (calidad del motor), #16524 (mazo) y
  `reading-eval` siguen siendo tarjetas aparte.

## Decisions taken on 2026-12-09

- La lectora es una voz, no una plantilla: carta → significado → acción, sin etiquetas, sin
  «no es X, es Y», sin cierre aforístico. La acción lleva verbo, objeto y momento; el último
  bubble cierra con la acción. ADR `0010-reading-voice.md`.
- «Si nada cambia» queda solo como idea en la última posición del amor, con palabras propias;
  nunca la frase literal. La persona conserva 1–3 frases para la venta; la lectura usa el
  formato del producto.
- `reading.examples` guarda 3 lecturas buenas y 2 anti-ejemplos. `reading.read` recibe los
  hechos del cliente, sanea el historial, normaliza alias de veredicto y repara hasta tres veces
  con los issues concretos si el guard detecta cualquier código: copia, «no es X, es Y»,
  etiquetas, largo, consejo profesional, terceros, género, cobertura, burbujas o veredicto. Una
  copia del mazo se regenera con las palabras clave de cada carta; la fórmula «no es X, es Y» se
  separa en dos frases y el consejo profesional se elimina antes de devolver la lectura.
- El largo es orientación, no regla: sí/no normalmente 70–100 palabras y 3–4 burbujas;
  preguntas 80–120 y 2–3; narrativa 350–450 y 5–6; bloque de tiempo 120–180 y 3. El guard
  solo frena extremos (binario 40–140/2–5, preguntas 50–160/2–4, tiempo 90–220/3,
  narrativa 250–550/4–7), sin gracia adicional. La lectora abre desde lo visible en frase
  simple, suma un segundo detalle visible, glosa en lenguaje cotidiano y cierra en la
  tendencia, sin tarea final. Dentro de una lectura nunca se deriva a un profesional; en
  preguntas financieras, legales o médicas solo se da la tendencia de la carta, sin las
  palabras prohibidas de decisión.
- El mazo es solo Marsella Lequart. Las 78 cartas se reescribieron: sin «no es X, es Y»,
  `other_*` sin estados internos, cierre con acción, 15–50 palabras. II/V usan los nombres
  Lequart «Junon (La Papisa)» y «Júpiter (El Papa)»; XVI conserva «La Torre» con «La Maison
  Dieu» como traducción asumida. ADR `0011-deck-choice.md`.
- `reading_eval` es la puerta de calidad; `reading_guard` marca los códigos. El eval real de
  p8 cerró los tres códigos de p7 con 11 lecturas y 0 issues; el A/B ciego dio 9/10 (90 %) a
  la lectora nueva.

## Decisions taken on 2026-12-13

- Las 78 cartas llevan `image_description` / `image_description_reversed` canónicas, escritas
  desde la imagen (10–60 palabras); el prompt las manda como «Lo visible» antes del significado
  y el guard vigila que la lectura no las copie. Las migraciones 0019–0023 actualizan el
  contenido.
- El modelo por defecto pasa a Haiku (`anthropic/claude-haiku-5.5`, migración 0021), alineado
  entre `Agent.model`, `settings.LLM_MODEL` y los fixtures. El veredicto binario va integrado
  en palabras, con el tema o la imagen, no en una burbuja seca ni forzado a la primera.

## Decisions taken on 2026-12-19

- El sistema pasa a **dos barajas**: `marsella` (la actual) y `rws` (Rider-Waite-Smith 1909). Un
  modelo `Deck` con clave natural por `slug`; `DeckCard.deck` con unicidad `(deck, slug)` — las dos
  comparten `mayor-00-loco` — y `Agent.deck` / `Reading.deck` para saber con cuál se leyó. Las cinco
  tiradas y los productos siguen siendo globales. Las barajas y las tarjetas con baraja se
  desactivan, nunca se borran. ADR `0012-multi-deck.md`.
- Los slugs RWS son canónicos de esa baraja: `mayor-01-mago`, `mayor-02-sacerdotisa`,
  `mayor-05-hierofante`, `mayor-08-fuerza`, `mayor-11-justicia`, `mayor-13-muerte`; los menores
  conservan el esquema de rangos. El admin muestra `deck` readonly al cambiar y filtra Cartas por
  baraja.
- Contrato de texto propio por baraja: Marsella cierra cada significado con una acción concreta
  (15–50 palabras); RWS usa el significado clásico adaptado y sin acción forzada (20–60 palabras).
  Las dos prohibiciones («no es X, es Y» y estados internos en `other_*`) siguen. `test_deck_quality`
  valida cada baraja con su regla.
- Los ejemplos de voz se parten por baraja: `reading.examples.marsella` y `reading.examples.rws`.
  `reading.system_prompt(agent)` busca el de la baraja del agente. La persona pierde «leía con un
  Marsella viejo» para no contradecir la baraja elegida.
- Lexa queda en `rws` (fixture y migración 0027). El laboratorio elige **agente** y la baraja sale
  de él; `manage.py chat|draw|deck` aceptan `--deck` y, sin él, usan la baraja del agente.
- Imágenes: `static/cards/marsella/` y `static/cards/rws/`, cada una con su `SOURCES.md`; RWS se
  redimensiona a 360 px sin recortar el borde del escaneo. La ruta se construye solo con
  `deck.card_image_path(deck, slug)`.
- `check_deck` valida por baraja (`--deck`), 78 cartas cada una, y `seed_deck` siembra por baraja
  desde su fixture.
- `reading_eval --deck <baraja>` usa el fixture de esa baraja: `reading_eval.marsella.json` (el que ya
  existía, renombrado) y `reading_eval.rws.json`, con casos de los cinco servicios y las cartas de su
  baraja.
- Lecturas alineadas: el binario es orgánico por defecto —sin campo veredicto, sin «depende de ti» y
  sin `lean` en el prompt; la variante forzada queda solo como A/B del laboratorio—; las glosas y las
  descripciones invertidas del mazo RWS se reescribieron en tono neutro y en el marco correcto; las
  lecturas no binarias cierran con una síntesis que responde la pregunta y se guarda en
  `Reading.synthesis` (fuera del guard); el guard marca «la tendencia» y las fórmulas de veredicto.
- Corrección del mismo día, tras el experimento A/B en el laboratorio (6 preguntas, dos evaluaciones
  ciegas): el binario volvió a la variante con veredicto parseado y `lean` como único camino —tres
  valores, sin «depende de ti», con la duda dicha desde las cartas—; la variante orgánica y el toggle
  A/B se eliminaron del motor, los prompts y el laboratorio.
- Segunda pasada de calidad el mismo día: los `other_*` de RWS se reescribieron en neutro
  (concuerdan con «la otra persona») y la dirección del Tres de Espadas invertido quedó explícita;
  persona/lectura suman las cláusulas de género sin antecedente y de solo-describir «Lo visible»
  (presupuestos 330/275) y el `READING_PROMPT` de respaldo de `seed_agent` quedó alineado; el guard
  marca «tendencia» en cualquier forma y el género asumido; el fixture de evaluación trae los cinco
  casos de regresión observados en vivo y la corrida real quedó puntuada como evidencia temporal.
- Tercera pasada el mismo día, tras el análisis de las salidas del laboratorio: la síntesis es
  condicional (solo narrativa y bloque de tiempo; instrucción que permite vacío y prohíbe repetir)
  porque en lecturas cortas medía ~84% de repetición; el centinela del bloque de tiempo se desacopló
  del texto editable de la instrucción (TIME_QUESTION como etiqueta estable) para que el laboratorio
  ya no muestre la instrucción JSON como pregunta; y las 78 descripciones visuales de RWS se
  auditaron contra sus imágenes (51 correcciones: el agente heredaba errores del dato, p. ej. el
  «manto naranja» del Rey de Bastos y el sombrero con plumas de la Sota de Espadas).
- Corrección: la síntesis se retiró por completo —en las corridas del laboratorio entorpecía más
  de lo que aportaba (~79% de repetición)— y el guard marca los descargos («solo leo cartas»,
  «no es consejo») que el modelo componía desde la cláusula de veto a saludos y el límite financiero.
- Cuarta pasada (evaluación GLM-5.3 de la corrida del laboratorio, 3,7/5): el prompt de cartas ya no
  etiqueta «derecha» ni «Tendencia» (solo «invertida» y «La carta apunta a:» en binario); el guard
  suma lenguaje de veredicto fuera del binario, inclinaciones abiertas, «depende de ti», eco de
  instrucción, coloquialismos, repetición contra el historial, afirmaciones visuales inventadas y
  género por concordancia; los ejemplos de voz y las glosas con metáfora visual se reescribieron y
  el dorado de evaluación quedó limpio de los patrones prohibidos.
- Quinta pasada (residuales de la repuntuación GLM y fidelidad visual): el generador recibe la
  imagen real de cada carta vía OpenRouter (copias rotadas 180° pre-generadas para invertidas,
  `static/cards/<baraja>-inv/`), con la consigna de que la imagen manda en lo visible; el guard
  suma cola post-veredicto sin consejo monetario, «se inclina hacia», variantes de descargo,
  género por concordancia y por figura del naipe, repetición contra el historial y copia del mazo
  desde 6 palabras.

## Decisions taken on 2026-12-21

- La agente y el proyecto pasan de Alexa a Lexa en todas sus variantes (`lexa`, `Lexa Tarot`,
  `lexa-tarot`, `lexa_tarot`): seed, fixtures y prompts vivos (migración 0033, reversible), marca del
  admin, docs vivas e infra (carpeta, remoto, base, host y proyecto Odoo). Las migraciones ya
  aplicadas y el historial de versiones de prompts conservan el nombre viejo como registro.
  La agente es Lexa (slug `lexa`); la migración 0033 renombró los prompts vivos y el historial conserva el nombre anterior.

## Decisions taken on 2026-12-25

- Lectura de amor premium por integración: la última posición de la instrucción
  narrativa y la voz «Hacia dónde va» abren desde lo visible de su carta y ponderan
  lo que trajeron las demás posiciones, sin re-nombrar cartas, respondiendo la
  pregunta con su plazo si lo trae; el anti-eco de la voz va sin citar las frases
  prohibidas («con las condiciones actuales», «no es un destino»), que el modelo
  repetía. Un lote de 10 lecturas de amor, con la base del laboratorio sincronizada
  desde `core/fixtures/prompts.json`, se repuntuó con GLM-5.3 (rúbrica de 5
  criterios × 5): 17,2/25 de promedio, sobre la meta de ≥16/25; la integración fue
  el criterio más bajo (2–4). La meta se alcanza y la síntesis solo-amor no se
  restaura: sigue retirada por la repetición medida en las pasadas anteriores.
- Artículo el/la al nombrar las cartas: el prompt de lectura lo ordena («con su
  artículo», tope 340) y el guard marca el nombre pelón o el artículo contrario
  con reparación automática; verificado en el laboratorio con una lectura de
  amor nueva (seis artículos correctos).
- Precios terminados en 5, siempre: la escalera oficial es **Una pregunta $45 · Sí o no $125 ·
  Consulta $195 · Consulta larga $295 · Lectura de amor $395**. La fuente única de siembra es
  `PRODUCT_CATALOG` (`core/services/products.py`); `Product.clean()` rechaza cualquier precio que
  no termine en 5 y el runtime lee los precios de la DB, nunca de los prompts (un test guard falla
  si un prompt lleva un monto). Supersede la escalera de ejemplo 129/199/299/399 del plan.
- No hay servicio gratis: la muestra gratuita se reemplaza por **Una pregunta**, un producto
  pagado normal y repetible de una carta a $45 (tarjeta `una-pregunta-whatsapp`). Se eliminan
  `Spread.is_sample`, el índice `one_sample_spread`, `Conversation.sample_used_at` y el concepto
  de muestra única por número (migraciones 0038-0040); la tirada `muestra` se renombra a
  `una-pregunta`. Supersede las decisiones del 2026-12-05 sobre la muestra gratis.
- `seed_products` siembra el catálogo por `(lexa, slug)` sin pisar ediciones del admin salvo
  `--force`, y nunca toca `pay_link`: los links de Mercado Pago se crean a mano por producto.

- Los cinco productos cuestan 45/125/195/295/395, todos terminados en 5, sembrados por
  `seed_products` desde `PRODUCT_CATALOG`.

## Rules every card inherits

- One door: `handle_inbound(payload)` in `core/channels/inbound.py` owns the inbound reaction
  (conversation, rate limit, queue). Webhook, worker and terminal are drivers, never logic; the
  state transitions land with `una-pregunta-whatsapp`.
- `Channel` protocol with a console adapter and a GoWA adapter; GoWA parsing and
  sending stay in `core/channels/gowa.py`.
- `now` and `rng` are injected arguments so time and draws are testable.
- Every LLM call has a `--fake` path; the default suite never touches the network.
- Tests: Django runner only, `venv/bin/python manage.py test`. No pytest.
- Identifiers and docstrings in English; everything the client reads is Spanish.
- New env keys update `.env.dev.example` and `.env.prod.example` in the same change.

## Still open

La política de divulgación, el nombre, la biografía y el protocolo de crisis quedaron cerrados
en `agent-persona-crisis`. Queda abierto el output eval: copia, hechos inventados y formato se
siguen en #16503 / #16524 / `reading-eval`. La divulgación `none` queda como riesgo asumido.

El bloque de tiempo no pide su objetivo 120–180/3 en `reading.instructions.time`; hoy recibe la
instrucción de preguntas y la propia, y el guard acepta 90–220/3. Alinear el prompt sigue abierto.

## Board

Odoo project `lexa-tarot`. Stages: Backlog, Sprint Backlog, Sprint in Progress,
Sprint Complete. Each card carries the frozen line `daridev: card/<slug>`, the tags
`django`, `ai` and `agent`, and one subtask per step.
