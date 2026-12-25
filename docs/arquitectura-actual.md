# Arquitectura actual de lexa-tarot

Estado: código de `core/` con dos barajas (`marsella` y `rws`), 2026-12-19: el mazo vive en la
base, el agente elige su baraja, el laboratorio lee con ella y las 78 cartas RWS están escritas.
Fuente: el código de `core/` y `project/`, más `docs/plan-arquitectura.md` y
`docs/records/spec.md` como intención de diseño.

**Leyenda de todos los diagramas**

- Línea sólida = implementado y en uso hoy.
- Línea punteada = previsto, no conectado, o cableado a medias.
- `❌` / `⚠️` = hueco real, no aspiracional.

---

## 0. Resumen en cuatro frases

1. **El camino de WhatsApp funciona, pero sin IA**: GoWA entra por `/gowa/`, el webhook guarda el
   mensaje y encola un `Job`; el worker lo reclama y contesta siempre `"recibido"`.
2. **El motor de lectura funciona en la terminal y en el laboratorio**: `manage.py chat` y
   `Mazo > Laboratorio` combinan el mazo (`DeckCard`), las tiradas (`Spread` + `SpreadPosition`) y
   OpenRouter. La terminal imprime y no guarda; el laboratorio muestra un chat y guarda `Reading`.
3. **El dashboard administra y ahora ejecuta una lectura**: administra agentes, productos,
   conversaciones, mensajes, lecturas, trabajos, el mazo y el laboratorio, pero no marca pagos, no
   dispara la entrega por WhatsApp y no tiene métricas de operación.
4. **El worker de WhatsApp sigue fuera del motor**: contesta `"recibido"`; la costura
   `worker → reading` es la que queda.

El laboratorio cerró la costura `admin → motor → Reading`; no cerró `WhatsApp → motor` ni la venta.

---

## 1. Vista de contexto (quién habla con quién)

```mermaid
flowchart LR
    Clienta["👤 Clienta<br/>WhatsApp"]
    GoWA["📡 GoWA<br/>WhatsApp no oficial"]
    Web["⚙️ Django web<br/>gunicorn · /gowa/ · /admin/"]
    Worker["⚙️ Django worker<br/>manage.py worker"]
    DB[("💾 Postgres<br/>estado + cola jobs")]
    LLM["🧠 OpenRouter<br/>DeepSeek V4.1 Flash"]
    Term["⌨️ Terminal local<br/>manage.py chat"]
    Operadora["🧑‍💼 Operadora<br/>navegador"]
    N8N["🔔 n8n<br/>avisos"]

    Clienta -->|"mensaje"| GoWA
    GoWA -->|"POST /gowa/ + secreto"| Web
    Web -->|"conversación, mensaje, job"| DB
    Worker -->|"reclama jobs"| DB
    Worker -->|"POST /send/message"| GoWA
    GoWA -->|"respuesta"| Clienta
    Operadora -->|"admin"| Web
    Term -->|"mazo y tiradas"| DB
    Term -->|"lecturas con IA (hoy solo aquí)"| LLM

    Web -.->|"❌ sin endpoints /api/pendientes y /api/fallos"| N8N
    N8N -.->|"futuro aviso"| Operadora

    classDef client fill:#FFE4B5,stroke:#333,stroke-width:2px,color:black
    classDef app fill:#87CEEB,stroke:#333,stroke-width:2px,color:darkblue
    classDef data fill:#E6E6FA,stroke:#333,stroke-width:2px,color:darkblue
    classDef external fill:#90EE90,stroke:#333,stroke-width:2px,color:darkgreen
    classDef gap fill:#FFB6C1,stroke:#DC143C,stroke-width:2px,color:black
    class Clienta,Operadora client
    class Web,Worker app
    class DB data
    class GoWA,LLM external
    class N8N gap
```

**Cómo leerlo.** Todo lo que ocurre en producción pasa por `web`, `worker` y Postgres. GoWA solo
llama hacia dentro (es cliente, no servidor) y el webhook entra por la red interna de Docker. La
operadora únicamente toca el admin. La terminal lee el mazo de Postgres y es el único sitio que llama
a OpenRouter; n8n está punteado porque hoy no tiene endpoints que consultar.

---

## 2. Las capas del proyecto

```mermaid
flowchart TB
    subgraph L1["1 · Entrada / drivers"]
        direction LR
        WH["🌐 core/views.py<br/>gowa_webhook"]
        AD["🖥️ core/admin.py<br/>Django Unfold"]
        CM["⌨️ manage.py<br/>chat · draw · deck · worker"]
    end

    subgraph L2["2 · Dominio / servicios"]
        direction LR
        IN["🚪 channels/inbound.py<br/>handle_inbound"]
        Q["🧾 queue.py<br/>debounce + horario"]
        DK["🃏 deck.py<br/>sorteo + tiradas"]
        RD["📖 reading.py<br/>prompt + parseo"]
    end

    subgraph L3["3 · Integración"]
        direction LR
        GW["📡 core/channels/gowa.py<br/>parsear · enviar"]
        LM["🧠 llm.py<br/>cliente OpenRouter"]
    end

    subgraph L4["4 · Datos"]
        direction LR
        MD["🗃️ core/models/<br/>13 modelos por dominio"]
        MG["🔁 migrations<br/>0001–0040"]
        JS["📄 data/deck.json · deck-rws.json<br/>solo seed"]
    end

    subgraph L5["5 · Externos"]
        direction LR
        PG[("💾 Postgres")]
        WA["📱 GoWA / WhatsApp"]
        ORA["☁️ OpenRouter"]
    end

    WH --> IN
    IN --> Q
    IN --> GW
    IN --> MD
    AD --> MD
    CM --> Q
    CM --> DK
    CM --> RD
    Q --> MD
    RD --> DK
    RD --> LM
    DK --> MD
    JS --> MG
    GW --> WA
    LM --> ORA
    MD --> PG

    classDef entry fill:#FFD700,stroke:#333,stroke-width:2px,color:black
    classDef domain fill:#90EE90,stroke:#333,stroke-width:2px,color:darkgreen
    classDef integration fill:#87CEEB,stroke:#333,stroke-width:2px,color:darkblue
    classDef data fill:#E6E6FA,stroke:#333,stroke-width:2px,color:darkblue
    classDef external fill:#DDA0DD,stroke:#333,stroke-width:2px,color:darkmagenta
    class WH,AD,CM entry
    class Q,DK,RD,IN domain
    class GW,LM integration
    class MD,MG,JS data
    class PG,WA,ORA external
```

| Capa | Responsabilidad | Archivos | Qué no hace |
|---|---|---|---|
| **Entrada** | Traducir HTTP, admin o teclado a llamadas de servicio | `core/views.py`, `core/admin.py`, `core/management/commands/*` | No decide reglas de negocio |
| **Dominio** | Debounce, horario, sorteo, tiradas, prompt, parseo y reacción a un mensaje | `core/services/queue.py`, `deck.py`, `reading.py`, `core/channels/inbound.py` | La lectura no toca DB; `deck` lee cartas y tiradas, no conoce productos |
| **Integración** | Aislar el formato de GoWA y de OpenRouter | `core/channels/gowa.py`, `core/services/llm.py` | No conoce conversaciones ni estados |
| **Datos** | Estado transaccional, cola, barajas, tiradas y sus fixtures | `core/models/`, `core/migrations/`, `data/deck.json`, `data/deck-rws.json` | Las barajas son tablas; el JSON solo alimenta el seed y las migraciones |
| **Pruebas** | Contrato de webhook, cola, mazo, lectura, laboratorio, prompts y admin | `core/tests/` (14 módulos + `helpers.py`) | No tocan la red ni Postgres: sqlite y `complete` inyectado |
| **Externos** | WhatsApp y modelos | GoWA, Postgres, OpenRouter | n8n todavía no está conectado |

La regla de diseño del plan —"webhook, worker y terminal son drivers, nunca lógica"— se cumple
parcialmente: `queue`, `reading` y `llm` son módulos puros; `deck` se volvió la puerta a la base de
datos (cartas y tiradas) sin conocer productos. `core/views.py` es ahora un driver fino: valida el
secreto y delega en `core/channels/inbound.py`, que conserva el rate limit y el `get_or_create`. El
worker todavía contiene la decisión de respuesta fija. La suite vive en `core/tests/`, un archivo por
tema.

---

## 3. Los caminos que hoy coexisten

Esta es la imagen que responde "cómo se relacionan las partes hoy". El laboratorio, el tercero, se
detalla en 3.1.

```mermaid
flowchart LR
    subgraph RUNTIME["✅ Camino WhatsApp · implementado, sin IA"]
        direction LR
        A1["📥 Webhook<br/>/gowa/"] --> A2["🧾 Job<br/>respond"] --> A3["⚙️ Worker"] --> A4["📡 gowa.enviar"] --> A5["💬 'recibido'"]
    end

    subgraph READING["🧪 Camino lectura · implementado, solo terminal"]
        direction LR
        B1["⌨️ manage.py chat"] --> B2["🃏 deck.draw"] --> B3["📖 reading.read"] --> B4["🧠 llm.complete"] --> B5["☁️ OpenRouter"] --> B6["🫧 burbujas en pantalla"]
    end

    subgraph DASH["🖥️ Dashboard · configuración y lectura"]
        direction LR
        C1["🧑‍💼 Operadora"] --> C2["Admin Unfold<br/>incluye el mazo"] --> C3[("💾 Postgres")]
    end

    A2 --> C3
    A3 --> C3
    B2 --> C3

    A3 -.->|"❌ falta: llamar al motor en vez del texto fijo"| B3
    B3 -.->|"❌ no persiste Reading"| C3
    C2 -.->|"❌ no marca pagado ni dispara entrega"| A3

    classDef ok fill:#90EE90,stroke:#333,stroke-width:2px,color:darkgreen
    classDef term fill:#87CEEB,stroke:#333,stroke-width:2px,color:darkblue
    classDef dash fill:#FFE4B5,stroke:#333,stroke-width:2px,color:black
    class A1,A2,A3,A4,A5 ok
    class B1,B2,B3,B4,B5,B6 term
    class C1,C2,C3 dash
```

**Consecuencia práctica**

- Un cliente real recibe `"recibido"` y nada más. El motor de lectura no se entera por WhatsApp.
- La terminal no guarda; el laboratorio sí: cada respuesta queda como `Reading` con su `spread`,
  visible en `Lecturas` con Origen Laboratorio.
- El admin edita el precio de un producto y su tirada; el laboratorio usa la tirada y el prompt del
  agente, pero ningún proceso lee el precio para vender.
- `Lecturas` ya no está vacía: tiene las corridas del laboratorio. Las de WhatsApp seguirán vacías
  hasta #4/#5.

### 3.1 El tercer camino: el laboratorio (#16537)

```mermaid
flowchart LR
    OP["🧑‍💼 Operadora"] --> VIEW["🖥️ /admin/core/spread/lab/"]
    VIEW --> SPR["🗄️ Spread + SpreadPosition<br/>5 tiradas"]
    VIEW --> AG["🗄️ Agent<br/>persona_prompt + reading_prompt + model + deck"]
    SPR --> DRAW["🎲 deck.draw_spread"]
    DRAW --> IMG["🃏 78 cartas de la baraja + static/cards/{marsella,rws}/*.webp"]
    IMG --> RD["📖 reading.read<br/>prompt exacto + modelo"]
    AG --> RD
    RD --> LLM["🧠 OpenRouter"]
    LLM --> CHAT["🫧 chat estilo WhatsApp"]
    CHAT --> R[("🗄️ Reading<br/>conversation NULL · spread · deck")]
    R --> ADM["🖥️ Lecturas · Origen Laboratorio"]

    classDef ok fill:#90EE90,stroke:#333,stroke-width:2px,color:darkgreen
    classDef data fill:#E6E6FA,stroke:#333,stroke-width:2px,color:darkblue
    classDef ext fill:#DDA0DD,stroke:#333,stroke-width:2px,color:darkmagenta
    class OP,VIEW,DRAW,RD,CHAT,ADM ok
    class SPR,AG,IMG,R data
    class LLM ext
```

| Pieza | Cómo funciona |
|---|---|
| Entrada | `Mazo > Laboratorio`, vista `admin_view` en `/admin/core/spread/lab/` |
| Servicio | Las 5 `Spread` activas; selector de agente activo y la baraja sale de su `Agent.deck`; no usa `Product` ni precios |
| Formulario | Pestañas de agente (si hay más de uno) y de servicio con clases de Unfold; sin `<select>` nativo |
| Posiciones | `Mazo > Posiciones`: lista de lectura que enlaza a la tirada; el inline sigue editando y validando |
| Previews | Miniatura en `DeckCard`; cartas de la última lectura en `Spread` (ficha y lista); miniaturas en `Reading` (lista, ficha e inline) |
| Tirada | Mismas reglas que la terminal: sin repetir, orientación 50 %, una carta por hueco |
| Imágenes | `static/cards/<baraja>/<slug>.webp`, 78 cartas Lequart 1890 y 78 RWS 1909 de dominio público; invertida por CSS |
| Prompt | `Prompt` es la fuente en runtime para persona, lectura, instrucciones (binario con veredicto y lean), voces, tiempo y `reading.examples.marsella` / `reading.examples.rws` (3 lecturas buenas + 2 anti cada uno). `Agent.persona_prompt` / `reading_prompt` quedan como respaldo. El admin de **Agentes** es un atajo editable: lee y escribe el mismo `Prompt`; el historial vive en **Prompts**. `seed_agent` siembra desde el fixture, `PromptVersion` guarda cada cambio y `dump_prompts` / `sync_prompts` mueven el pack entre entornos. `reading_guard` marca la salida y `reading_eval --deck <baraja>` corre el baseline/real con el fixture de esa baraja; `reading.read` recibe los hechos del cliente, sanea el historial y repara hasta tres veces con los issues concretos; una copia del mazo se regenera con palabras clave, y sanea «no es X, es Y» y el consejo profesional. |
| Modelo | El laboratorio exige agente y pasa `Agent.model` (Haiku por defecto); `chat` cae a `settings.LLM_MODEL` si no hay agente activo |
| Chat | Pregunta a la derecha, burbujas del LLM a la izquierda, veredicto con su etiqueta legible en sí/no |
| Amor | Usa la **situación** como pregunta y las 6 posiciones narrativas |
| Guardado | Una `Reading` por bloque: el tiempo (`question_index=0`) y cada pregunta: `deck`, `spread`, `question_index`, `question`, `cards`, `verdict`, `bubbles`; `conversation=NULL`; `delivered_at=NULL` |
| Rastro | `reading.read(trace=...)` expone mensajes exactos, modelo, latencia y respuesta cruda en el panel de detalles |
| Sin coste | Completion simulada: no llama a OpenRouter y **no guarda** `Reading` |
| Binario | ✅ Campo `veredicto` en el JSON (solo `si`, `no_por_ahora`, `todavia_no`) + `lean` de la carta en el prompt; la duda se dice desde las cartas, sin fórmula. La variante orgánica se probó en el laboratorio en diciembre de 2026 y se retiró (sin toggle A/B) |

**Las cinco tiradas que el laboratorio sabe correr:** Una pregunta (1 pregunta, 1 carta), Sí o no (3
preguntas, 3 cartas), Consulta (3 preguntas, 6 cartas: tiempo de 3 + 1 por pregunta), Consulta
larga (5 preguntas, 8 cartas: tiempo de 3 + 1 por pregunta) y Lectura de amor (narrativa, 6 cartas).
Consulta y larga leen primero el bloque de tiempo (pasado, presente, futuro) como lectura propia y
después una carta por pregunta.

**Lo que el laboratorio no hace:** WhatsApp, pagos, intake, producto, corrección manual de una carta
suelta y subida de imágenes desde el admin.

---

## 4. Camino WhatsApp en detalle

### 4.1 Secuencia actual (respuesta fija)

```mermaid
sequenceDiagram
    autonumber
    participant C as 👤 Clienta
    participant G as 📡 GoWA
    participant V as ⚙️ Vista /gowa/
    participant Q as 🧾 Tabla jobs
    participant W as ⚙️ Worker
    participant D as 💾 Postgres

    C->>G: mensaje
    G->>V: POST /gowa/ (X-Webhook-Secret)
    V->>V: valida secreto, handle_inbound parsea y descarta fromMe/grupos/canales
    Note over V: core/views.py delega en core/channels/inbound.py
    V->>D: get_or_create Conversation (agent activo)
    V->>D: cuenta mensajes entrantes de la última hora
    alt 30 o más
        V->>D: needs_review = true
        V-->>G: 200 sin encolar
    else normal
        V->>D: INSERT Message (wa_id único)
        V->>Q: upsert job respond (run_at)
        V-->>G: 200 accepted
    end
    Note over Q: one_pending_per_kind<br/>una ráfaga = un solo job
    W->>Q: claim FOR UPDATE SKIP LOCKED
    W->>W: human_mode? → job done sin enviar
    W->>G: POST /send/message "recibido"
    G-->>C: mensaje
    W->>D: INSERT Message (out)
    W->>Q: status = done
```

### 4.2 Reglas que ya están implementadas

| Regla | Dónde | Comportamiento |
|---|---|---|
| Idempotencia del webhook | `Message.wa_id` único + `IntegrityError` | Un reintento de GoWA no duplica ni mueve timestamps |
| Rate limit | `views.py`, 30/h por conversación | Ignora el mensaje y marca `needs_review` |
| Debounce | `Job` + índice parcial `one_pending_per_kind` | Varios mensajes seguidos actualizan `run_at`; se ejecuta uno |
| Horario | `queue.next_run_at` | Dentro de 08–22 responde en 10–18 s; fuera, hasta la mañana |
| Modo humano | `Conversation.human_mode` | El worker descarta el job sin enviar |
| Reintentos | `worker._run` | 5 intentos con backoff 30·2^n; luego `failed` |
| Recuperación | `worker._claim` | Jobs `running` con más de 10 min vuelven a `pending` |
| Dry run | `gowa.enviar` | `GOWA_BASE_URL` vacío = solo log, no envía |

### 4.3 Lo que el worker todavía no hace

`worker._respond` es literalmente:

- si no hay conversación o `human_mode` → `done`;
- si hay: `text = "recibido"`, `gowa.enviar`, guarda `Message` saliente, `done`.

No construye contexto, no llama a `reading`, no usa `Agent.persona_prompt`, no usa
`Agent.reading_prompt`, no usa `Product`, no crea `Reading` y no mueve `Conversation.state`.
Los `Job.Kind.DELIVER` y `SUMMARIZE` existen en el modelo, pero `_dispatch` los marca `done` sin
hacer nada.

---

## 5. Pieza 1 — Las barajas y las tiradas

La baraja **es una tabla** desde #16493: `DeckCard` guarda las 78 cartas de cada baraja, `Spread` +
`SpreadPosition` guardan las tiradas (globales, las comparten las dos). Desde el cambio a RWS hay dos
barajas, `marsella` y `rws`, y cada agente elige la suya con `Agent.deck`. `data/deck.json` y
`data/deck-rws.json` quedan como fixtures del seed y de las migraciones de datos; el runtime nunca los
lee.

```mermaid
flowchart TB
    JSON["📄 data/deck.json · deck-rws.json<br/>fixtures · 78 cartas cada uno"] -->|"0010 · 0012 · 0019–0023 · 0026 + seed_deck"| DECK[("🗄️ Deck<br/>marsella · rws")]
    DECK --> CARD[("🗄️ DeckCard<br/>slug único por baraja")]
    ADM0["🖥️ Mazo > Barajas<br/>sin borrar"] --> DECK
    ADM1["🖥️ Mazo > Cartas<br/>baraja y slug readonly"] --> CARD
    AG["🧑‍💼 Agent.deck<br/>elige la baraja"] --> LOAD
    CARD -->|"solo activas de la baraja"| LOAD["🔍 deck.load(deck)"]
    LOAD --> DRAW["🎲 deck.draw / draw_spread<br/>SystemRandom · sin repetir · 50% invertida"]
    SPR[("🗄️ Spread + SpreadPosition<br/>kind · posiciones · hueco de pregunta")] -->|"deck.positions()"| DRAW
    ADM2["🖥️ Mazo > Tiradas<br/>inline de posiciones"] --> SPR
    DRAW --> CARDS["🃏 [{id, name, position, reversed}]"]
    CARDS --> RD["📖 reading.read()"]
    RD --> PROMPT["📝 prompt con descripción visible y significado<br/>lean en el binario; ejemplos de la baraja"]
    RD --> SAVED[("🗄️ Reading<br/>deck · spread")]

    PROD["🗄️ Product<br/>spread · kind · questions"] -->|"clean(): kind y preguntas == huecos"| SPR
    PROD -.->|"❌ el worker aún no vende ni lee Product"| RD
    CHECK["✅ check_deck --deck<br/>coherencia · 78 por baraja"] --> CARD

    classDef data fill:#E6E6FA,stroke:#333,stroke-width:2px,color:darkblue
    classDef logic fill:#90EE90,stroke:#333,stroke-width:2px,color:darkgreen
    class JSON,DECK,CARD,SPR,CARDS,PROD,SAVED data
    class ADM0,ADM1,ADM2,AG,LOAD,DRAW,RD,PROMPT,CHECK logic
```

**Qué hay dentro de los fixtures** (no runtime)

- `data/deck.json` (marsella) y `data/deck-rws.json` (rws): 78 entradas cada uno, 22 arcanos mayores
  y 56 menores (4 palos × 14 rangos).
- Cada carta: `name`, `arcana`, `suit`/`rank` o `number`, `keywords`, `meaning`, `lean`,
  `reversed_keywords`, `reversed_meaning`, `reversed_lean`, `other_meaning`,
  `other_reversed_meaning`, `image_description` / `image_description_reversed`.
- `lean` / `reversed_lean` solo pueden ser `si`, `no`, `depende`. Viajan en el prompt únicamente
  en el binario, como punto de partida del veredicto parseado (favorable a lo que el cliente
  desea; una pregunta en negativo invierte la redacción, no el lean). En las lecturas no binarias
  no se imprimen: el modelo lee la carta sin inclinación precargada.
- `other_meaning` / `other_reversed_meaning` describen en tercera persona cómo llega la otra
  persona; la posición "La otra persona" lee solo esos campos (ADR 0003). Se reescribieron en
  diciembre de 2026 con concordancia en «la otra persona» (nunca el género de la carta) y sin
  pronombres él/ella; el guard caza el género asumido sin antecedente en la pregunta.
- `image_description` / `image_description_reversed` describen lo que se ve en la imagen. El prompt
  las manda como «Lo visible» antes del significado y el guard vigila que la lectura no las copie.
  Las invertidas se escriben en el marco de la carta invertida (lo que quedaba arriba en la derecha
  queda cerca del borde inferior, verificado contra `static/cards/rws/` en diciembre de 2026). Las
  78 descripciones se auditaron imagen por imagen contra sus `.webp` el 23 de diciembre de 2026
  (51 correcciones de elementos, colores y posiciones; el agente heredaba los errores del dato).
- Contrato de texto, distinto por baraja: Marsella cierra cada significado con una acción concreta
  (15–50 palabras); RWS usa el significado clásico reescrito en diciembre de 2026 en tono neutro
  —sin coloquialismos marcados, sin fraseo propio de un solo dominio (amor/dinero) y sin cierres de
  consejo— y **sin acción forzada** (20–60 palabras).
  Las dos prohíben «no es X, es Y» y los estados internos en `other_*`; `test_deck_quality` valida
  cada baraja con su regla.
- Validación estricta antes de tocar la base (`seed_deck.load_fixture`): 78 claves, 22 mayores, 14
  por palo, sin claves duplicadas y textos no vacíos. La migración 0010 lee el fixture de Marsella y
  las cinco tiradas están escritas a mano en ella, para que una base nueva migre sin código de
  servicios; 0012 y 0019–0023 completan el texto de la otra persona y las descripciones visuales, y
  0026 siembra las 78 cartas RWS.

**Barajas, cartas y tiradas en la base**

- `Deck`: `slug`, `name`, `description`, `active`, con clave natural por `slug` para los fixtures.
  Dos filas: `marsella` y `rws`.
- `DeckCard`: `deck` (FK `PROTECT`) y `slug` **único por baraja** (`UniqueConstraint(deck, slug)`, así
  las dos comparten `mayor-00-loco`), `name`, `arcana`, `suit` / `rank` o `number`, `keywords` /
  `reversed_keywords` separadas por comas, `meaning`, `reversed_meaning`, `image_description` /
  `image_description_reversed`, `other_meaning` / `other_reversed_meaning`, `lean` / `reversed_lean`,
  `active`. `clean()` exige mayor con número 0–21 sin palo/rango, menor con palo y rango sin número,
  textos no vacíos y leans del conjunto cerrado.
- `Spread`: `slug`, `name`, `kind` (`questions` / `binary` / `narrative`), `description`, `active`.
  Las tiradas son globales:
  las dos barajas usan las mismas cinco.
- `SpreadPosition`: `order` (1..N, único por tirada), `label` y `question_index` (0 = sin pregunta:
  narrativa o bloque de tiempo; 1..N en preguntas). Las preguntas van de 1 a N sin huecos y el 0 va
  antes de la pregunta 1. `Spread.clean()`
  valida lo persistido y el formset del inline valida lo que se está escribiendo; una tirada activa
  sin posiciones se rechaza (solo se puede dejar vacía desactivándola).
- `Product.spread` (FK `PROTECT`): `Product.clean()` exige tirada en productos activos,
  `Product.kind == Spread.kind`, `questions == max(question_index)` y **precio terminado en 5**.
  `cards_main` y `cards_other` ya no existen. `Product.description` guarda el texto con el que se
  ofrece al cliente; lo siembra `seed_products` desde `PRODUCT_CATALOG`
  (`core/services/products.py`: 45/125/195/295/395) y no se edita en el admin.
- Admin: **Mazo > Barajas / Cartas / Tiradas**. `slug` congelado al cambiar (y `deck` en Cartas),
  borrado deshabilitado (se desactiva), acciones Desactivar/Reactivar, filtro por baraja en Cartas,
  inline de posiciones y sin simulador de tiradas.

**Qué es una tirada hoy** (filas de `Spread`, no código; iguales para las dos barajas)

| Tirada | `kind` | Preguntas | Cartas | Reparto |
|---|---|---|---|---|
| `una-pregunta` | `questions` | 1 | 1 | 1 posición en el hueco 1 |
| `sino` | `binary` | 3 | 3 | 1 carta por pregunta |
| `consulta` | `questions` | 3 | 6 | 3 de tiempo (0) + 1 por pregunta |
| `larga` | `questions` | 5 | 8 | 3 de tiempo (0) + 1 por pregunta |
| `amor` | `narrative` | 0 | 6 | 6 posiciones narrativas en el hueco 0 |

**Comandos**

- `manage.py seed_deck [--deck marsella|rws]` siembra desde el fixture de cada baraja; sin `--deck`
  hace las dos. Crea por slug lo que falte y reporta cuántas filas creó por baraja; `--force` es el
  reseteo deliberado (reescribe contenido, reactiva y reconstruye posiciones). Nunca se corre en
  deploy: 0010 y 0026 siembran una base nueva.
- `manage.py seed_products [--force]` siembra los 5 productos de Lexa desde `PRODUCT_CATALOG`
  (crea lo que falte por slug, sin pisar ediciones del admin salvo con `--force`; nunca toca
  `pay_link`). Nunca se corre en deploy: se corre a mano tras `seed_agent` y `seed_deck`.
- `manage.py check_deck [--deck <slug>]` valida coherencia de cartas, tiradas sin posiciones y
  productos activos sin tirada (su `full_clean()` también custodia el precio terminado en 5).
  Cuenta por baraja (78 es el invariante de cada una) y avisa,
  sin fallar, si hay menos de 78 activas. `--audit` lista las imágenes y los rótulos.
- `manage.py deck --deck <slug>`, `manage.py draw --deck <slug> --shape <tirada>` y
  `manage.py chat [--agent <slug>] [--deck <slug>]` leen la base; sin `--deck` usan la baraja del
  agente.

**La costura que queda**: `Product` ya apunta a su `Spread` y la validación impide que el `kind` o las
preguntas diverjan, pero el worker no lee `Product`: la venta todavía no elige tirada ni congela la
compra.

---

## 6. Pieza 2 — El motor de lectura y el LLM

### 6.1 Secuencia actual (terminal)

```mermaid
sequenceDiagram
    autonumber
    actor O as 🧑‍💻 Operadora
    participant CLI as 🖥️ manage.py chat
    participant SPR as 🗄️ Spread + SpreadPosition
    participant DK as 🃏 deck
    participant DB as 💾 Postgres
    participant R as 📖 reading
    participant L as 🧠 llm
    participant OR as ☁️ OpenRouter

    O->>CLI: elige tirada y escribe preguntas
    CLI->>SPR: tiradas activas, kind y huecos
    CLI->>DK: deck.load(baraja del agente)
    loop una vez por bloque: tiempo (hueco 0) y cada pregunta (una sola si es narrativa)
        CLI->>DK: draw_spread(tirada, baraja, hueco, exclude=cartas usadas)
        DK->>DB: DeckCard activas de la baraja + posiciones de la tirada
        DK-->>CLI: cartas con posición y orientación
        CLI->>R: read(pregunta, cartas, kind, prompt, history)
        R->>R: construye system + user con historia, cartas y reglas
        R->>L: complete(messages)
        L->>OR: POST /chat/completions (3 intentos)
        OR-->>L: texto
        L-->>R: texto
        R->>R: limpia fences, parsea JSON, repara o degrada
        R-->>CLI: burbujas
        CLI-->>O: imprime burbujas
    end
    Note over CLI,R: nada de esto escribe en Postgres
```

### 6.2 Qué hace bien el motor

| Pieza | Detalle |
|---|---|
| Contexto | Prompt de sistema + los ejemplos de la baraja (`reading.examples.<baraja>`) + un turno de usuario con los hechos del cliente, historia saneada, pregunta y cartas (descripción visible + significado + la imagen real de la carta como parte multimodal —rotada 180° si invertida, desde `static/cards/<baraja>-inv/`—, con la acción de ejemplo del mazo recortada; el `lean` viaja solo en el binario) |
| Catálogo | `build_messages` recibe el catálogo ya cargado y lo exige si hay cartas; `lab._read` y `chat` hacen un solo `deck.load(deck)` por sesión, con la baraja del agente |
| Voz | "La otra persona" en tercera persona; "Hacia dónde va" abre desde lo visible de su carta, pondera lo que trajeron las demás posiciones sin re-nombrar cartas y responde hacia dónde sigue la situación, nunca como destino fijo, sin repetir las palabras de la instrucción y nombrando el plazo si la pregunta lo trae; sin la frase «si nada cambia» ni la palabra «tendencia» |
| Formato | Tres contratos con largo como orientación (questions 80–120 palabras/2–3 burbujas, binary 70–100/3–4 con campo veredicto (`si`/`no_por_ahora`/`todavia_no`, sin «depende de ti») y el `lean` de la carta como punto de partida, narrative 350–450/5–6); el bloque de tiempo usa solo su instrucción (tres burbujas, una por posición; ver el apartado 6.3); el guard solo frena bandas anchas (50–160, 40–140, 250–550 y 90–220 palabras), sin margen extra |
| Guard y eval | `reading_guard` marca copia, fórmulas, etiquetas («tendencia» en cualquier forma, «se inclina a…», «depende de ti», descargos «solo leo cartas»/«no es consejo», lenguaje de veredicto en servicios no binarios, eco de la instrucción de voz, coloquialismos), largo, límites, terceros, artículo y género de la carta, género asumido sin antecedente en la pregunta (pronombres y concordancia), afirmaciones visuales sin base en la carta, repetición contra el historial de la sesión y cobertura; `reading.read` repara hasta 3 veces con los issues concretos, regenera con palabras clave si copia el mazo y sanea «no es X, es Y» y el consejo profesional; `reading_eval --deck <baraja>` corre el baseline/real con el fixture de esa baraja (`core/fixtures/reading_eval.<baraja>.json`) |
| Robustez | Si el JSON falla: quita fences, intenta reparar corchetes, extrae strings de `burbujas`, y si nada funciona parte el texto por párrafos |
| Transporte | Timeout 30 s, tope 1200 tokens, 3 intentos con backoff, `reasoning` apagado en los tres contratos |
| Testabilidad | `reading.read` recibe `complete` inyectado; la suite usa `--fake` y nunca toca la red |

La tarjeta #16493 no tocó `reading.py` ni `llm.py`: el motor sigue recibiendo las cartas y devolviendo
burbujas igual, y `reasoning` sigue apagado para `questions`, `binary` y `narrative`.
El trabajo de lectura del 2026-12-13 sí cambió `prompts.py`, `reading.py` y `reading_guard.py`
(descripciones visuales, voz plana y bandas suaves); `llm.py` no cambió y el contrato de burbujas se
mantiene. `LlmClientTests` y `ReadingCoreTests` prueban ese contrato sin cambios.

### 6.3 Lo que queda desconectado

- **La terminal no persiste**: `manage.py chat` construye y descarta; el laboratorio sí guarda
  `Reading` con `spread` y `conversation=NULL`.
- **El worker no usa el prompt del agente**: `chat` y el laboratorio leen el catálogo de `Prompt`
  (con `persona_prompt` + `reading_prompt` como respaldo); solo el worker sigue con el texto fijo.
- **El worker no usa el modelo del agente**: `chat` y el laboratorio pasan `Agent.model`; el worker
  no llama al motor.
- **`Product` no entra en la lectura**: el `kind` sale de `Spread.kind`; el producto vendido, su
  precio y su `intake` siguen fuera del sorteo y del prompt.
- **El bloque de tiempo usa solo su instrucción** (cerrado en diciembre de 2026):
  `reading.instructions.time` lleva su propio contrato (tres burbujas de 40–60 palabras, sin
  veredictos ni «tendencias») y `read()` ya no le suma la instrucción de preguntas; el guard lo
  valida en su banda 90–220/3.
- **No hay entrega por WhatsApp**: el worker no llama a `reading.read`, no parte la respuesta en
  mensajes espaciados y no escribe `Reading.delivered_at`.

---

## 7. Pieza 3 — El dashboard

El dashboard es **Django admin con Unfold**, en `/admin/`. No es una SPA ni una app aparte.
Su navegación es explícita en `UNFOLD["SIDEBAR"]` y cada modelo registrado hereda
`project.admin_base.ModelAdminUnfoldBase`.

```mermaid
flowchart LR
    OP["🧑‍💼 Operadora"] --> ADM["🖥️ /admin/<br/>Unfold"]

    ADM --> OPS
    ADM --> MAZO
    ADM --> CFG
    ADM --> ACC

    subgraph OPS["Operación"]
        direction TB
        CV["Conversaciones ✅<br/>estado, producto, preguntas, human_mode"]
        MS["Mensajes ✅<br/>entrantes y salientes"]
        RC["Lecturas ⚠️<br/>laboratorio escribe; WhatsApp no"]
        JB["Trabajos ✅<br/>estado, run_at, intentos, error"]
    end

    subgraph MAZO["Mazo"]
        direction TB
        DC["Cartas ✅<br/>78 · slug readonly · sin borrar"]
        SP["Tiradas ✅<br/>kind + posiciones · slug fijo"]
        PS["Posiciones ✅<br/>lista + enlace a la tirada"]
        LB["Laboratorio ✅<br/>tirada, chat, prompt, sin coste"]
    end

    subgraph CFG["Configuración"]
        direction TB
        AG["Agentes ✅<br/>prompt versionado, horario, disclosure"]
        PR["Productos ✅<br/>precio, link, intake, tirada, kind"]
    end

    subgraph ACC["Acceso"]
        direction TB
        US["Usuarios ✅"]
        GR["Grupos ✅"]
    end

    ADM -.->|"❌ acciones que faltan"| ACT["Marcar pagado<br/>Enviar como tú<br/>Métricas del día<br/>Avisos de sesión"]

    classDef admin fill:#87CEEB,stroke:#333,stroke-width:2px,color:darkblue
    classDef ok fill:#90EE90,stroke:#333,stroke-width:2px,color:darkgreen
    classDef gap fill:#FFB6C1,stroke:#DC143C,stroke-width:2px,color:black
    class OP,ADM admin
    class CV,MS,JB,DC,SP,PS,LB,AG,PR,US,GR ok
    class RC,ACT gap
```

| Necesidad del plan (apartado 15) | Estado |
|---|---|
| Ver conversaciones y mensajes | ✅ |
| Editar personalidad con historial | ✅ (`AgentVersion`) |
| Editar prompts con historial | ✅ persona, lectura, instrucciones, voces, tiempo y `reading.examples.marsella` / `reading.examples.rws` (`Prompt` + `PromptVersion`); atajo editable en Agentes |
| Exportar y sincronizar prompts | ✅ `dump_prompts` / `sync_prompts` con dry-run, validación y versiones |
| Catálogo editable | ⚠️ `Product` se edita y valida contra su tirada, pero el runtime no lo lee |
| Historial de lecturas | ✅ laboratorio escribe con Origen; WhatsApp no |
| Probar una tirada y el LLM desde el dashboard | ✅ #16537 `Laboratorio` |
| Ver el prompt, el modelo y la respuesta cruda | ✅ #16537 panel de detalles |
| Guardar la lectura con su tirada | ✅ `Reading.spread`; conversación opcional |
| Modo sin coste | ✅ simula sin OpenRouter y no guarda |
| Ver la cola | ✅ |
| Marcar pagado | ❌ no existe la acción |
| Tomar control y "enviar como tú" | ⚠️ `human_mode` pausa al worker; no hay caja de envío |
| Métricas del día | ❌ |
| Administrar mazo y tiradas | ✅ #16493 (`DeckCard`, `Spread`, `SpreadPosition`) |
| Posiciones en el sidebar | ✅ #16537 lista de lectura; el inline edita |
| Previews de las cartas | ✅ #16537 en `DeckCard` y `Reading`; layout en `Spread` |
| Agente Lexa | ⚠️ #16412 `seed_agent` crea nombre/slug desde el fixture; todos los prompts viven en `Prompt` y el `Agent` queda como respaldo |
| Asignar tirada y validar preguntas | ✅ `Product.spread` + `Product.clean()` |

Además, el admin es la única puerta de la operadora: no hay endpoints para que n8n consulte
pendientes o fallos, y no hay acción que mueva una conversación a `en_lectura`. El laboratorio ya
ejecuta el motor y guarda lecturas, pero no mueve estados ni entrega por WhatsApp.

---

## 8. Matriz de conexiones (la respuesta corta)

| Desde → Hacia | Mecanismo | Estado |
|---|---|---|
| Clienta → GoWA | WhatsApp | ✅ (externo) |
| GoWA → web | `POST /gowa/` + `X-Webhook-Secret` | ✅ |
| web → Postgres | ORM: conversación, mensaje, job | ✅ |
| web → cola | upsert de `Job` pendiente | ✅ |
| worker → cola | claim con `FOR UPDATE SKIP LOCKED` | ✅ |
| worker → GoWA | `POST /send/message` | ✅ |
| worker → motor de lectura | llamada directa a `reading.read` | ❌ no existe |
| motor de lectura → OpenRouter | HTTP con reintentos | ✅ terminal y laboratorio |
| motor de lectura → Postgres | guardar `Reading` / `Message` | ✅ laboratorio; ❌ WhatsApp/terminal |
| motor de lectura → mazo y tiradas | `deck.py` lee `DeckCard` / `Spread` de Postgres | ✅ terminal y laboratorio |
| admin → Postgres | ORM | ✅ |
| admin → posiciones | `SpreadPositionAdmin` de lectura; enlace a la tirada | ✅ #16537 |
| admin → previews | `static/cards/<baraja>/` en `DeckCard` y `Reading` | ✅ #16537 |
| admin → agente | `seed_agent` crea Lexa y sus prompts solo si no existe | ✅ #16412 |
| admin → laboratorio | `/admin/core/spread/lab/` con `admin_view` | ✅ #16537 |
| laboratorio → mazo y tiradas | `deck.draw_spread` sobre `DeckCard` / `Spread` | ✅ #16537 |
| laboratorio → motor / OpenRouter | `reading.read` + `llm.complete` con `Agent.model` | ✅ #16537 |
| laboratorio → Postgres | `Reading` con `spread`, `deck` y `conversation=NULL` | ✅ #16537 |
| laboratorio → imágenes | `static/cards/<baraja>/<slug>.webp` | ✅ #16537 |
| admin → mazo y tiradas | `DeckCard`, `Spread` + inline de `SpreadPosition`; se desactiva, no se borra | ✅ #16493 |
| admin → producto | `Product.spread` + `clean()` (kind y preguntas == huecos) | ✅ validación; el runtime aún no lo lee |
| admin → worker | marcar pagado, forzar entrega | ❌ no existe |
| n8n → web | `/api/pendientes/`, `/api/fallos/` | ❌ no existe |
| worker → n8n | aviso de fallo | ❌ no existe |

---

## 9. Modelo de datos actual

Trece modelos. `DeckCard`, `Spread` y `SpreadPosition` llegan con #16493 (migración 0009);
`Product.spread` sustituye a `cards_main` / `cards_other`; `Prompt` y `PromptVersion` llegan con
#16412 (migración 0016, seed 0017); `Deck` y las tres claves de baraja (`DeckCard.deck`,
`Agent.deck`, `Reading.deck`) llegan con el cambio a RWS (migraciones 0024–0027).

Los modelos viven en `core/models/` por dominio —`agent.py`, `deck.py`, `commerce.py`,
`conversation.py`, `prompt.py`, `reading.py`— y `__init__.py` los reexporta. Mismo `app_label`
(`core`), sin migración: `from core.models import X` sigue funcionando.

```mermaid
erDiagram
    Agent ||--o{ AgentVersion : versiona
    Prompt ||--o{ PromptVersion : versiona
    Agent ||--o{ Product : ofrece
    Agent ||--o{ Conversation : atiende
    Conversation ||--o{ Message : contiene
    Conversation |o--o{ Reading : registra
    Conversation ||--o{ Job : encola
    Product ||--o{ Reading : origina
    Product ||--o{ Conversation : compra
    Spread ||--o{ Product : tipifica
    Spread |o--o{ Reading : registra
    Spread ||--o{ SpreadPosition : compone
    Deck ||--o{ DeckCard : compone
    Deck ||--o{ Agent : lee
    Deck ||--o{ Reading : registra

    Deck {
        bigint id PK
        string slug UK
        string name
        text description
        bool active
    }

    Agent {
        bigint id PK
        string slug UK
        string name
        bigint deck_id FK
        text persona_prompt
        text reading_prompt
        string model
        string disclosure
        int hours_start
        int hours_end
        bool active
    }

    AgentVersion {
        bigint id PK
        bigint agent_id FK
        text prompt
        datetime created_at
    }

    Prompt {
        bigint id PK
        string key UK
        string name
        string kind
        text text
        text description
        bool active
        datetime updated_at
        bigint updated_by_id FK
    }

    PromptVersion {
        bigint id PK
        bigint prompt_id FK
        text text
        datetime created_at
        bigint created_by_id FK
    }

    DeckCard {
        bigint id PK
        bigint deck_id FK
        string slug
        string name
        string arcana
        string suit
        string rank
        int number
        text keywords
        text reversed_keywords
        text image_description
        text image_description_reversed
        text meaning
        text reversed_meaning
        text other_meaning
        text other_reversed_meaning
        string lean
        string reversed_lean
        bool active
    }

    Spread {
        bigint id PK
        string slug UK
        string name
        text description
        string kind
        bool active
    }

    SpreadPosition {
        bigint id PK
        bigint spread_id FK
        int order
        string label
        int question_index
    }

    Product {
        bigint id PK
        bigint agent_id FK
        bigint spread_id FK "nullable"
        string slug
        string name
        string kind
        int questions
        decimal price
        text description
        string pay_link
        json intake
        bool active
    }

    Conversation {
        bigint id PK
        bigint agent_id FK
        bigint product_id FK
        string phone
        string name
        date birthdate
        text situation
        string state
        text summary
        datetime last_inbound_at
        bool human_mode
        bool needs_review
        int questions_total
        int questions_used
        datetime session_expires_at
        datetime paid_at
        datetime last_session_at
    }

    Message {
        bigint id PK
        bigint conversation_id FK
        string wa_id UK
        string direction
        text body
        json raw
        datetime created_at
    }

    Reading {
        bigint id PK
        bigint conversation_id FK "nullable"
        bigint deck_id FK
        bigint product_id FK "nullable"
        bigint spread_id FK "nullable"
        int question_index
        text question
        json cards
        string verdict
        json bubbles
        datetime delivered_at
        datetime created_at
    }

    Job {
        bigint id PK
        bigint conversation_id FK
        string kind
        json payload
        datetime run_at
        string status
        datetime started_at
        int attempts
        text last_error
        datetime created_at
    }
```

**Quién escribe qué (hoy)**

| Tabla | webhook | worker | admin | comandos |
|---|---|---|---|---|
| `Agent` | — | — | crear/editar | — |
| `AgentVersion` | — | — | al guardar `persona_prompt` | — |
| `Deck` | — | — | crear/editar/desactivar (sin borrar) | las migraciones 0024 crean `marsella` y `rws` |
| `DeckCard` | — | — | crear/editar/desactivar (sin borrar) | `seed_deck` y las migraciones 0010 y 0026 crean |
| `Spread` | — | — | crear/editar/desactivar (sin borrar) | `seed_deck` y la migración 0010 crean |
| `SpreadPosition` | — | — | inline de la tirada | `seed_deck` y la migración 0010 crean |
| `Product` | — | — | crear/editar (con tirada) | `seed_products` crea el catálogo inicial |
| `Conversation` | crear + `last_inbound_at` + `needs_review` | — | editar | — |
| `Message` | entrante | saliente | solo lectura | — |
| `Reading` | — | — | laboratorio crea; WhatsApp no | — |
| `Job` | crear/actualizar `run_at` | estado, intentos, error | solo lectura | worker crea en tests |

Las restricciones que sostienen el diseño: `Message.wa_id` único, `Conversation` único por
`(agent, phone)`, `Product` único por `(agent, slug)`, `Deck.slug` único, `DeckCard` único por
`(deck, slug)`, `Spread.slug` único,
`(spread, order)` único y el índice parcial
`one_pending_per_kind` sobre `Job`. `Product.spread` es `PROTECT`: borrar una tirada usada exige
desasignarla primero (en la práctica, se desactiva). `Reading.conversation` es opcional para las
lecturas del laboratorio y `Reading.spread` es `SET_NULL`: una lectura sobrevive a que se borre la
tirada, aunque el admin la desactiva. `Reading.deck` y `Agent.deck` son `PROTECT`: la baraja no se
borra mientras alguien lea con ella. Las 78 imágenes de cada baraja viven en
`static/cards/<deck>/<slug>.webp` (`marsella` y `rws`); no son un campo de `DeckCard`.

---

## 10. Estados de la conversación: declarados vs. usados

```mermaid
stateDiagram-v2
    [*] --> nuevo
    nuevo --> vendiendo : venta activa (previsto)
    vendiendo --> esperando_pago : link enviado (previsto)
    esperando_pago --> en_lectura : operadora marca pagado (previsto)
    en_lectura --> entregada : 0 preguntas o 24 h (previsto)
    vendiendo --> humano : human_mode (previsto)
    esperando_pago --> humano : human_mode (previsto)
    en_lectura --> humano : human_mode (previsto)
    humano --> vendiendo : se libera (previsto)
    entregada --> [*]

    note right of nuevo
        Hoy el código solo escribe "nuevo".
        Ninguna transición está implementada.
    end note
```

| Campo | Escrito hoy | Efecto hoy |
|---|---|---|
| `state` | solo `nuevo` al crear | Ninguno; es una máquina de estados declarada |
| `human_mode` | admin | El worker descarta el job |
| `needs_review` | webhook al pasar 30/h | Ninguno automático; se ve en el admin |
| `paid_at` | nunca | No hay flujo de pago |
| `questions_total` / `questions_used` | nunca | No hay bucle de preguntas |
| `session_expires_at` | nunca | No hay cierre a 24 h |
| `summary` | nunca | No hay resumen rodante |

---

## 11. Despliegue previsto y real

```mermaid
flowchart LR
    GOWA["📡 GoWA<br/>contenedor existente · solo tailnet"]

    subgraph COOLIFY["☁️ VPS Hetzner · Coolify"]
        direction TB
        WEB["⚙️ web<br/>gunicorn project.wsgi"]
        WK["⚙️ worker<br/>manage.py worker"]
        DB[("💾 Postgres 16")]
        WEB --> DB
        WK --> DB
    end

    N8N["🔔 n8n"]
    OPS["📱 WhatsApp operadora"]

    GOWA -->|"webhook por red interna"| WEB
    WK -->|"POST /send/message"| GOWA
    WEB -.->|"❌ endpoints sin construir"| N8N
    N8N -.->|"futuro aviso"| OPS

    classDef app fill:#87CEEB,stroke:#333,stroke-width:2px,color:darkblue
    classDef data fill:#E6E6FA,stroke:#333,stroke-width:2px,color:darkblue
    classDef external fill:#90EE90,stroke:#333,stroke-width:2px,color:darkgreen
    classDef gap fill:#FFB6C1,stroke:#DC143C,stroke-width:2px,color:black
    class WEB,WK app
    class DB data
    class GOWA external
    class N8N,OPS gap
```

La operadora entra por HTTPS al admin de `web`; no se dibuja para no cruzar la red interna con el
tráfico de navegador. OpenRouter lo llaman `manage.py chat` y el laboratorio del admin, no el worker.
`start.sh` valida el contrato de entorno (`check_env`), comprueba que no falten migraciones
(`makemigrations --check`) y migra antes de arrancar Gunicorn. La migración 0010 siembra las 78
cartas y las cinco tiradas; 0012 completa el texto de la otra persona; 0013 hace opcional
`Reading.conversation` y añade `Reading.spread`; 0019–0023 completan y corrigen las descripciones
visuales; 0021 fija Haiku como modelo por defecto; 0024 crea `Deck` y añade las claves de baraja,
0025 las rellena, 0026 siembra las 78 cartas RWS y 0027 pone a Lexa en `rws`; 0033 renombra la agente y los prompts vivos de Alexa a Lexa; 0038 añade `Product.description`, 0039 retira `is_sample` y `sample_used_at`, y 0040 renombra la tirada `muestra` a `una-pregunta`. `data/deck.json`,
`data/deck-rws.json` y `static/cards/<deck>/*.webp` viajan en
la imagen y `collectstatic` sirve las imágenes; `seed_deck` nunca corre en deploy y `check_deck` se
puede llamar a mano o desde CI (todavía no está en `start.sh`). El laboratorio es una vista del admin:
no añade un proceso. El worker sigue siendo un proceso aparte, con el mismo código y la misma base de
datos, y sigue sin llamar al motor. El desarrollo local levanta web y worker en tmux con `./dev.sh` y
`portless`.

---

## 12. Las deudas de conexión, con su tarjeta

| Hueco | Qué falta exactamente | Tarjeta del spec |
|---|---|---|
| Worker responde fijo | Llamar al motor, construir contexto, partir en burbujas, espaciar envíos | `una-pregunta-whatsapp` (#4) y `paid-consulta` (#5) |
| Motor no persiste | La terminal no persiste; el laboratorio guarda `Reading`; WhatsApp no | #16537 y `paid-consulta` (#5) |
| Prompts del agente sin uso | El worker no los usa; `chat` y el laboratorio sí | #16537 y `agent-persona-crisis` (#3) |
| Producto sin uso en runtime | Vender, congelar `Conversation.product`, preguntas y vencimiento | `paid-consulta` (#5) y `other-products` (#6) |
| Dashboard sin acciones | El laboratorio ejecuta el motor; faltan pagado, envío como tú y métricas | #16537 y `dashboard-operation` (#7) |
| n8n desconectado | `/api/pendientes/`, `/api/fallos/`, avisos | `ops-alerts` (#8) |
| Estados sin transiciones | `handle_inbound` ya es la única puerta; faltan las transiciones de `Conversation.state` | `una-pregunta-whatsapp` (#4) |

#16493 ya cerró dos deudas: el mazo vive en la base (`DeckCard`, `Spread`, `SpreadPosition`, seed,
admin y `check_deck`) y `catalog.py` / `SHAPES` desaparecieron; `Product` apunta a su `Spread` y la
validación impide que el `kind` o las preguntas divergan. La deuda que queda de ese lado es de
runtime: el worker todavía no lee ni la tirada ni el producto.

#16537 cerró la costura `admin → motor → Reading`: el laboratorio dibuja, interpreta y guarda, con
el prompt/modelo del agente y las 78 imágenes. Queda `worker → motor` (WhatsApp) y la venta.

El cambio a RWS cerró el borde de la baraja: `Deck`, `DeckCard.deck`, `Agent.deck` y `Reading.deck`,
las 78 cartas RWS con su propio contrato de texto, los ejemplos de voz por baraja, las imágenes en
`static/cards/<baraja>/` y `check_deck --deck`. El worker sigue sin leer ni la baraja ni el producto.

La secuencia del spec es deliberada: primero el valor (mazo → lectura terminal), luego el canal
(una pregunta), luego el dinero (consulta pagada), luego la operación (dashboard). El dashboard se
ignoró a propósito hasta su tarjeta, **no por olvido**; el laboratorio es su primera acción, no la
consola completa.

---

## 13. Guion de 8 slides (si esto se presenta)

| # | Slide | Diagrama |
|---|---|---|
| 1 | Qué es el sistema y quién habla con quién | Contexto (C4-1) |
| 2 | Las cinco capas y los archivos que las sostienen | Capas |
| 3 | El estado real: los caminos que hoy coexisten | Dos caminos + laboratorio (3.1) |
| 4 | Cómo entra y sale un mensaje de WhatsApp | Secuencia webhook |
| 5 | El mazo, las tiradas y los cinco servicios (ya en la base) | Decks |
| 6 | Cómo se convierte una tirada en texto con IA | Secuencia lectura |
| 7 | Qué ve y qué puede hacer: laboratorio, mazo y lecturas; pagos y WhatsApp no | Dashboard + ER |
| 8 | Los huecos y la siguiente tarjeta | Matriz + deudas |

**Idea fuerza para cerrar**: la arquitectura no está mal, está **a medio cablear**. Las piezas
existen y tienen buenos límites; el mazo, su catálogo y el laboratorio ya ejecutan y guardan. Lo que
falta es la costura `worker → reading → Reading` (WhatsApp) y la costura `admin → Producto →
worker` (venta/entrega). Eso son #4/#5 y #16412, no un rediseño.
