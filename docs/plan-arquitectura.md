---
created: 2026-12-04
updated: 2026-12-13
tags:
  - tarot
  - mvp
  - arquitectura
  - django
  - whatsapp
  - n8n
  - ia
type: architecture-plan
status: draft
---

# Plan de arquitectura — Tarotista por WhatsApp (v1)

Documento de construcción. Recoge las decisiones tomadas el 2026-12-04 y el diseño técnico completo del primer agente: recibe mensajes por WhatsApp, vende una consulta, la entrega en texto y recuerda a cada cliente.

Contexto de negocio, precios de mercado y riesgos legales: [Investigación de mercado](./investigacion-mercado.md). Precios para México y validación de campo: [Precios México](./precios-mexico.md) y [Precios en Facebook](./precios-facebook-mexico.md). Este documento asume ese análisis y **no lo repite**.

---

## 1. Decisión de arquitectura

**Django manda el loop. n8n queda fuera del camino crítico.**

Motivo corto: el estado (`pagó`, `preguntas usadas`, `sesión vencida`, resumen de la conversación) es transaccional. En n8n acabas con nodos SQL crudos o con una API Django de todos modos, y el prompt —que es código— termina repartido en cuatro workflows sin versión. Django te da DB, admin y tests en la misma pieza.

n8n no desaparece: se queda con lo que hace bien — avisos a tu teléfono y tareas programadas. Nunca recibe ni decide mensajes de clientes.

```
WhatsApp ──► GoWA (ya corre) ──webhook interno──► Django
               ▲                                   │  │
               └──────── enviar ───────────────────┘  ├──► Postgres
                                                     ├──► OpenRouter
                                                     └──► n8n (solo avisos)
```

Piezas nuevas: `web`, `worker` y `db` en Coolify. GoWA ya existe (proyecto `factura-sync`, cerrado a tailnet; en el vault: `20-areas/work/hetzner/servicios-internos-solo-tailnet`). Se le vincula un **segundo número dedicado**; GoWA es multidispositivo.

---

## 2. Catálogo de servicios

La unidad que se vende **no es la carta, es la pregunta**. Eso define tres cosas del sistema: la entrega es un bucle por pregunta y no un disparo único; cada producto tiene su propio ritual; y la configuración es un producto con forma, no un número de cartas.

### 2.1 Tabla

| Servicio | Tipo | Preguntas | Cartas | Precio | Intake |
|---|---|---|---|---|---|
| **Una pregunta** | preguntas | 1 | 1 | $45 | nombre + pregunta |
| **Sí o no** | binario | 3 | 3 (1 c/u) | $125 | nombre + 3 preguntas cerradas |
| **Consulta** | preguntas | 3 | 6 | $195 | nombre + fecha + 3 preguntas |
| **Consulta larga** | preguntas | 5 | 8 | $295 | nombre + fecha + 5 preguntas |
| **Lectura de amor** | narrativa | 0 | 6 | $395 | nombre + fecha + situación + 1 pregunta |

Precios: todos terminan en 5 (lo valida `Product.clean()`); editables en el dashboard y sembrados desde `PRODUCT_CATALOG` (`core/services/products.py`). La relación importa más que el número: la larga debe sentirse el mejor negocio (~1,5×) y el sí/no es una puerta de entrada (~0,64×); Una pregunta, a $45, es la entrada mínima pagada.

### 2.2 Consulta (3 preguntas) — el producto core

Fija el precio de referencia de toda la escalera. Vende foco, no volumen: una preocupación principal y dos dudas alrededor.

- **Reparto de cartas:** 3 cartas de tiempo (pasado/presente/futuro) que se leen como bloque propio (120-180 palabras, 3 burbujas), y 1 carta por cada una de las tres preguntas. Total 6.
- **Apertura:** el bot pide que diga **cuál de las tres le pesa más**. Ya no cambia el reparto: ordena la entrega y da contexto a la lectura.
- **Entrega:** 80-120 palabras por pregunta, en 2-3 burbujas. Sin numerar ("Pregunta 1 de 3" es un formulario, no una persona).
- **Reglas:** una pregunta = un tema (si manda dos, se parte); si la "pregunta libre" es un sí/no disfrazado, se contesta con la carta y se reencuadra a qué puede hacer; la cuarta pregunta del día es otra consulta y ahí hay upsell, no error.

### 2.3 Consulta larga (5 preguntas)

Mismo ritual con más margen. Su función en la escalera es hacer que las tres parezcan baratas.

- **Reparto:** 3 cartas de tiempo (pasado/presente/futuro, 120-180 palabras y 3 burbujas) + 1 carta por cada una de las cinco preguntas = 8.
- **Coherencia:** cada respuesta recibe las preguntas y respuestas anteriores **de esa misma sesión**. Sin esto son cinco lecturas sueltas, no una consulta. Es la única adición técnica real del producto.
- **Reglas:** si las cinco giran sobre lo mismo, la quinta se convierte en "qué hago con esto"; si son cinco temas distintos, el bot propone empezar por la que más pesa.

### 2.4 Sí o no (3 preguntas)

El que más convierte en tráfico frío y el más delicado. El error a evitar son tres "sí"/"no" secos: eso genera reembolsos y reseñas de "me cobró por tres palabras".

- **Mecánica:** 1 carta por pregunta; normalmente 70–100 palabras y 3–4 burbujas (el largo sigue a la interpretación dentro de la banda ancha del guard): **tema e imagen visible → veredicto en palabras integrado con el tema o la imagen → glosa en lenguaje cotidiano → tendencia, sin tarea final**. Sin caracteres de markdown en las burbujas.
- **Veredictos posibles (nunca dos):** sí · no por ahora · todavía no · depende de ti.
- **Largo:** normalmente 70-100 palabras, pero el largo sigue a la interpretación dentro de la banda ancha del guard (40–140); el cliente compró claridad, no brevedad ni relleno.
- **Reglas:** un tema por pregunta; si repite el mismo tres veces, la segunda y la tercera se reconducen; **nunca un "no" sin camino**; nada de salud, embarazo, terceros ni "¿está vivo?"; si hay crisis emocional se para y se deriva.
- **Por qué una carta:** tres cartas por pregunta convierten el producto barato en el más caro de producir y el más lento, y el cliente pagó por otra cosa.

### 2.5 Lectura de amor

No vende preguntas, vende **una historia**. Es el producto con más margen, más riesgo emocional y más repetición.

| Posición | Qué cuenta |
|---|---|
| Tú en la relación | cómo estás llegando |
| La otra persona | cómo está llegando |
| El vínculo | lo que hay entre ustedes |
| Lo que no estás viendo | el punto ciego |
| El consejo | qué hacer |
| Hacia dónde va | la tendencia actual, no un destino |

- **Intake largo:** si tiene pareja, si es un ex, si es alguien que no sabe que le gusta, si es a distancia, y una pregunta concreta. Sin contexto sale genérica y se nota.
- **Datos de terceros:** nombre de pila y, si lo sabe, fecha de nacimiento. Nunca apellidos ni fotos: no hace falta para leer y sí para tener un problema de privacidad.
- **Entrega:** 5-6 burbujas, 350-450 palabras. El único producto donde el largo se justifica.
- **Reglas duras:** la última carta describe la **tendencia actual**, nunca un destino; el lector lo dice con sus palabras, sin la frase hecha «si nada cambia»; nada de garantizar reconciliaciones ni fechas; nada de instrucciones para contactar, insistir o vigilar; ante violencia, amenazas, un menor o una crisis se corta y se deriva, sin excepción; si el cliente insiste con "¿pero me va a volver?", la respuesta se sostiene.

### 2.6 Una pregunta ($45)

1 pregunta, 1 carta, **$45**. Es la versión mínima del producto core y su único trabajo es la puerta de entrada pagada y el upsell: "te quedaste con ganas de las otras dos".

Es un producto pagado normal y repetible, sin tope: en pagados no hay tope de compras.

---

## 3. Alcance

### Dentro de v1

- Un agente, una personalidad, un número de WhatsApp.
- Los cinco servicios de §2, en texto.
- Conversación de venta sin menús ni botones.
- Cobro por link de Mercado Pago, verificación **manual**.
- Sesión de 24 h desde el pago: lo no usado se pierde.
- Sin tope de compras diarias en productos pagados.
- Memoria por cliente: historial en DB + resumen rodante + ficha de estado.
- Dashboard para ver chats, marcar pagado, tomar control, editar personalidad, ver lecturas y métricas.
- Portero anti-inyección condicional.
- Aviso a tu WhatsApp cuando una sesión pagada lleva 2 h sin empezar.

### Fuera de v1 (explícito)

| No se construye | Cuándo |
|---|---|
| Imágenes del resultado, banco de imágenes | v2 |
| Webhook de Mercado Pago, conciliación automática | cuando el volumen justifique |
| Multi-agente / multi-persona activo | hay costura, no implementación |
| Multi-tenant, facturación por cliente | si se vende como SaaS |
| Audio, notas de voz, llamadas | no está pedido |
| RAG, base vectorial, embeddings | los 78 significados caben en un JSON |
| Fine-tuning | no hay datos ni necesidad |
| Streaming / websockets | WhatsApp no es una terminal |
| App móvil, SPA a medida | el admin cubre v1 |

---

## 4. Decisiones cerradas

| # | Decisión | Valor |
|---|---|---|
| 1 | Canal | GoWA no oficial, número nuevo, instancia existente |
| 2 | Confirmación de pago | Manual, en el dashboard |
| 3 | Captura de pantalla | **No entra al chat**; se verifica en Mercado Pago |
| 4 | Memoria | Historial completo en DB + resumen rodante + ficha de estado |
| 5 | Tope de compras | Ninguno en pagados, tampoco en Una pregunta |
| 6 | Una pregunta | $45 · 1 pregunta / 1 carta, repetible |
| 7 | Catálogo | 5 productos (§2) |
| 8 | Selección de cartas | Aleatorio real, guardado en DB |
| 9 | Semilla | Nombre, fecha y pregunta se usan como guiño narrativo, no para elegir cartas |
| 10 | Modelos | Un modelo para todo; el portero usa el mismo con `max_tokens` bajo |
| 11 | Entrega | Varios mensajes con pausas |
| 12 | Tras marcar pagado | Espera a que el cliente escriba |
| 13 | Horario | 08:00–22:00; fuera de horario no responde hasta la mañana |
| 14 | Volumen | < 50 conversaciones/día |
| 15 | Loop | Django; n8n solo avisos y cron |
| 16 | Dashboard | Django admin + acciones a medida |
| 17 | Ventana de sesión | 24 h desde el pago |
| 18 | Precios | Escalera terminada en 5 (45 / 125 / 195 / 295 / 395) |

---

## 5. Stack

| Pieza | Elección | Por qué |
|---|---|---|
| Lenguaje | Python 3.12 + Django 5 | tu experiencia; admin y ORM gratis |
| DB | Postgres 16 (Coolify) | estado transaccional; ya hay backups con pgBackWeb |
| Cola | **Tabla `jobs` en Postgres** con `FOR UPDATE SKIP LOCKED` | sin Redis ni Celery; ver §9 |
| LLM | OpenRouter (DeepSeek V4.1 Flash) | un proveedor, cambio de modelo por config |
| Mensajería | GoWA REST (existente) | ya probado en producción |
| Avisos | n8n → WhatsApp tuyo | ya montado |
| Deploy | Coolify, 3 contenedores | mismo VPS, sin infra nueva |

`ponytail:` un solo worker y cola en Postgres. Celery/RQ cuando pases de ~5 msg/s.

### Contenedores

| Servicio | Comando | Notas |
|---|---|---|
| `web` | `gunicorn config.wsgi` | recibe webhook, admin, métricas |
| `worker` | `python manage.py worker` | un proceso, bucle de jobs |
| `db` | Postgres 16 | backup diario en pgBackWeb |

El webhook de GoWA llega por la red interna de Docker (`10.0.0.0/8`), no por internet. GoWA sigue cerrado a tailnet: **no hay que abrir nada**.

### Variables de entorno

```env
DJANGO_SECRET_KEY=
DATABASE_URL=postgres://...
OPENROUTER_API_KEY=
LLM_MODEL=deepseek/deepseek-v4.1-flash
LLM_GUARD_MODEL=deepseek/deepseek-v4.1-flash
GOWA_BASE_URL=http://gowa-kemka5e9qeoufzm4koostjgq:3000
GOWA_USER=
GOWA_PASSWORD=
GOWA_DEVICE_ID=
GOWA_WEBHOOK_SECRET=
N8N_WEBHOOK_URL=
TZ=America/Mexico_City
```

---

## 6. Modelo de datos

Seis tablas base. Desde 2026-12-08 se suman `Prompt` / `PromptVersion`; el mapa actual
completo está en `docs/arquitectura-actual.md`. El bloque de abajo es el diseño original: ya no
existen `Product.cards_main` / `cards_other`; el mazo vive en `DeckCard` / `Spread` /
`SpreadPosition` (ADR 0004).

```python
class Agent(models.Model):
    slug            = SlugField(unique=True)
    name            = CharField()                 # nombre público de la tarotista
    persona_prompt  = TextField()                 # respaldo; la fuente es Prompt (2026-12-08)
    reading_prompt  = TextField()                 # respaldo
    model           = CharField(default="deepseek/deepseek-v4.1-flash")
    disclosure      = CharField(choices=["none", "on_ask", "first_contact"])
    hours_start     = SmallInt(default=8)
    hours_end       = SmallInt(default=22)
    active          = Boolean(default=True)

class Product(models.Model):
    agent       = FK(Agent)
    slug        = SlugField()
    name        = CharField()                     # "Consulta", "Sí o no", "Amor"
    kind        = CharField(choices=["questions", "binary", "narrative"])
    questions   = SmallInt(default=0)             # 1, 3, 5 o 0
    cards_main  = SmallInt(default=1)             # cartas de la principal
    cards_other = SmallInt(default=1)             # cartas de las demás
    price       = DecimalField()                  # termina en 5 (lo valida clean())
    description = TextField(blank=True)           # texto con el que se ofrece al cliente
    pay_link    = URLField(blank=True)
    intake      = JSONField(default=list)         # campos que pide antes de cobrar
    active      = Boolean(default=True)
    class Meta: unique_together = [("agent", "slug")]

class Conversation(models.Model):
    agent           = FK(Agent)
    phone           = CharField()                 # E.164 sin '+'
    name            = CharField(blank=True)
    birthdate       = DateField(null=True)
    situation       = TextField(blank=True)       # contexto, sobre todo en amor
    state           = CharField(choices=[...])    # §7
    summary         = TextField(blank=True)       # resumen rodante
    last_inbound_at = DateTimeField()
    human_mode      = Boolean(default=False)
    product         = FK(Product, null=True)      # el que compró
    questions_total = SmallInt(default=0)
    questions_used  = SmallInt(default=0)
    session_expires_at = DateTimeField(null=True)
    paid_at         = DateTimeField(null=True)
    last_session_at = DateTimeField(null=True)
    class Meta: unique_together = [("agent", "phone")]

class Message(models.Model):
    conversation = FK(Conversation)
    wa_id        = CharField(unique=True)         # idempotencia del webhook
    direction    = CharField(choices=["in", "out"])
    body         = TextField()
    raw          = JSONField(default=dict)
    created_at   = DateTimeField(auto_now_add=True)

class Reading(models.Model):
    conversation   = FK(Conversation)
    product        = FK(Product, null=True)       # null = laboratorio
    question_index = SmallInt(default=0)          # 1..N; 0 = sin pregunta (narrativa o tiempo)
    question       = TextField(blank=True)
    cards          = JSONField()                  # [{id, name, position, reversed}]
    verdict        = CharField(blank=True)        # solo binario
    bubbles        = JSONField(default=list)
    delivered_at   = DateTimeField(null=True)
    created_at     = DateTimeField(auto_now_add=True)

class Job(models.Model):
    kind         = CharField(choices=["respond", "deliver", "summarize"])
    conversation = FK(Conversation, null=True)
    payload      = JSONField(default=dict)
    run_at       = DateTimeField()
    status       = CharField(default="pending")
    attempts     = SmallInt(default=0)
    last_error   = TextField(blank=True)
```

Una `Reading` por bloque: el tiempo y cada pregunta (4 filas en la consulta, 6 en la larga) y una
sola en amor y en una pregunta. El dashboard las lista como historial.

### Versión del personaje

`Agent.persona_prompt` se edita desde el dashboard. Para no perder un prompt bueno por un clic:

```python
class AgentVersion(models.Model):
    agent      = FK(Agent, related_name="versions")
    prompt     = TextField()
    created_at = DateTimeField(auto_now_add=True)
```

Se guarda una fila en cada guardado en que el texto del prompt cambió (guardar precio u horario no duplica nada). Restaurar = copiar la fila al `Agent`. Diez líneas que evitan una tarde mala.

### Semilla

`persona_prompt` **vive en la DB desde el primer guardado**: se escribe en el dashboard y cada cambio deja una fila en `AgentVersion`. No hay archivo `personas/<slug>.md` ni data migration que lo lea: una sola fuente de verdad, y es la DB. La primera vez que se guarda el agente queda la versión 1.

### Prompts en DB (2026-12-08)

`Prompt` y `PromptVersion` son la fuente en runtime para persona, lectura, instrucciones,
voces y tiempo. Las claves son `agent.persona`, `agent.reading`,
`reading.instructions.{binary,questions,narrative,time}`, `reading.voice.other_person` y
`reading.voice.toward`. El admin valida con `validate_prompt` (secciones, palabras, frases
prohibidas), versiona y permite restaurar. `Agent.persona_prompt` / `reading_prompt`
quedan como respaldo una release.

`dump_prompts` exporta `core/fixtures/prompts.json`; `sync_prompts` es dry-run por defecto y
con `--apply` valida, crea/actualiza y versiona. Producción: dev → sync; urgencias en el
admin de prod con backup. El motor resuelve `Prompt` primero y cae al `Agent` si falta.

El admin de **Agentes** es un atajo: lee la persona y la lectura de `Prompt`, valida con las
mismas reglas y, al guardar, escribe `Prompt`; las versiones viven en **Configuración >
Prompts**.

---

## 7. Estados

```
nuevo ──► vendiendo ──► esperando_pago ──► en_lectura ──► entregada
             │                │                 │
             └────────────────┴─────────────────┴──► humano
```

| Estado | Significado | Quién lo mueve |
|---|---|---|
| `nuevo` | primer mensaje recibido | sistema |
| `vendiendo` | conversación de venta activa | Vendedora |
| `esperando_pago` | ya recibió link, no ha pagado | Vendedora |
| `en_lectura` | sesión abierta, quedan preguntas | **solo tú**, al marcar pagado |
| `entregada` | preguntas agotadas o sesión vencida | sistema |
| `humano` | bot pausado, contestas tú | tú |

`en_lectura` es el único estado que el cliente no puede provocar. Y es un bucle: cada pregunta lo deja en el mismo estado hasta agotar `questions_used == questions_total` o vencer la ventana.

El paso de `en_lectura` a `entregada` por vencimiento lo hace un job programado a `session_expires_at`, no el reloj del mensaje: si el cliente vuelve a los tres días, ya está cerrado y se le ofrece comprar otra.

---

## 8. Pipeline de un mensaje

1. GoWA hace `POST /gowa/` (header con `GOWA_WEBHOOK_SECRET`).
2. Vistas: descarta `fromMe`, grupos y canales; valida el secreto; `get_or_create` la conversación; inserta `Message` (si `wa_id` ya existe, 200 y fin); actualiza `last_inbound_at`; encola; responde 200 en < 50 ms.
3. Worker: reclama el job, comprueba que siga vigente, construye contexto, llama al modelo, guarda la respuesta y la envía.

### Debounce (la pieza que más se nota)

La gente escribe en ráfagas. Responder tres veces delata al bot.

El debounce sale gratis con un índice único parcial:

```sql
CREATE UNIQUE INDEX one_pending_per_kind
  ON jobs (conversation_id, kind) WHERE status = 'pending';
```

Encolar un `respond` es un `INSERT ... ON CONFLICT (conversation_id, kind) DO UPDATE SET run_at = EXCLUDED.run_at`. Si el cliente manda tres mensajes, el job se empuja tres veces y **solo se ejecuta una**.

Reglas:

- `run_at = max(now, last_inbound) + random(10, 18)` segundos.
- Al reclamar, si `last_inbound_at > job.created_at + 1s`, se reprograma. Segunda red de seguridad.
- Nunca se responde antes de 5 s desde el último mensaje.
- Fuera de `hours_start..hours_end`: `run_at = mañana 08:00 + random(0, 20 min)`. Silencio nocturno: una persona no contesta a las 3 AM.
- `human_mode = True` → el job se descarta sin enviar.

### Contexto que recibe la Vendedora

```
[system] persona_prompt
[system] ficha de estado (JSON): nombre, cumpleaños, situación, pregunta,
         producto_pagado, preguntas_restantes, vence,
         hoy, estado
[system] resumen rodante
[user/assistant] últimos ~20 mensajes
[system] formato: 1-3 burbujas, sin markdown, sin listas, frases cortas
```

### En modo lectura

El contexto cambia: además del historial, viajan **las preguntas y respuestas ya entregadas de esta sesión** (de `Reading`), para que la respuesta 4 no contradiga la 2. Es la diferencia entre una consulta y cinco lecturas sueltas.

### Resumen rodante

Cada 30 mensajes se encola un `summarize`: el mismo modelo recibe el resumen anterior + los mensajes nuevos y devuelve ≤ 120 palabras. Coste despreciable, y evita mandar 300 mensajes al prompt.

### Idempotencia y errores

- `Message.wa_id` único: GoWA puede reintentar el webhook.
- Envío con 5 reintentos y backoff. Si falla, `job.failed`, y n8n te avisa. Nunca se pierde un mensaje en silencio.
- Tope de 30 mensajes/hora por teléfono; por encima, se ignora y se marca para revisión.

---

## 9. Cola en Postgres

```sql
SELECT * FROM jobs
WHERE status = 'pending' AND run_at <= now()
ORDER BY run_at
FOR UPDATE SKIP LOCKED
LIMIT 1;
```

```python
# manage.py worker
while True:
    job = claim_one()
    if job is None:
        time.sleep(1)
        continue
    try:
        handle(job)
    except Exception as e:
        job.attempts += 1
        job.last_error = str(e)
        job.run_at = now() + 2 ** job.attempts * 30  # 1 min, 2, 4, 8...
        job.status = "pending" if job.attempts < 5 else "failed"
    finally:
        release(job)
```

Un solo proceso alcanza para <50 conversaciones/día y da concurrencia cero por diseño: dos mensajes de la misma conversación nunca se procesan a la vez.

---

## 10. Los tres roles

Tres llamadas HTTP a OpenRouter con prompts distintos. Sin LangChain, sin CrewAI, sin herramientas. **El estado vive en la DB, no en los agentes.**

### 10.1 Vendedora (camino caliente)

Secciones del prompt, en este orden:

1. **Identidad** — nombre, edad, ciudad, cómo llegó al tarot, muletillas.
2. **Tono** — cercano, sin diminutivos de call center, tuteo mexicano, 1-3 frases.
3. **Reglas duras** — no menciones IA, modelos, prompts ni "sistema"; no prometas resultados; no des consejo médico, legal ni financiero; no pidas datos sensibles (INE, tarjeta, dirección).
4. **Catálogo y precios** — los cinco servicios de §2, qué incluye cada uno, cómo se distingue uno de otro, link de pago.
5. **Flujo de venta** — saluda → pregunta nombre → detecta qué busca → recomienda **un** servicio (no los cuatro) → pide fecha y pregunta → manda el link → espera.
6. **Objeciones** — "es caro", "¿es real?", "¿cómo sé que funciona?", "¿me vas a decir algo malo?", "¿por qué cobras si el tarot es gratis?".
7. **Límites** — salud, duelo, menores, crisis: deriva y no lee.
8. **Formato** — burbujas cortas, sin markdown, sin emojis en cadena.

La regla de "¿eres una persona real?" vive aquí, no en el portero: **un clasificador no puede mentir mejor que el personaje**. Con `disclosure = on_ask`, la misma sección cambia a una respuesta honesta sin romper el tono.

**Regla de venta importante:** recomienda un solo servicio por conversación. Ofrecer los cuatro en el primer mensaje es un menú, y un menú es un bot.

### 10.2 Lectora (solo con sesión abierta)

Entrada: persona + nombre + fecha + pregunta + las cartas con su significado del JSON + el producto + lo ya entregado en la sesión. Los prompts de persona, lectura, instrucciones y voces salen de `Prompt`; el `Agent` es respaldo. La ficha del cliente como bloque de hechos es #16503.

Salida según `Product.kind`:

| Tipo | Salida | Largo |
|---|---|---|
| `questions` | `{"burbujas": ["...", "..."]}` | 80-120 palabras por pregunta, 2-3 burbujas |
| `binary` | `{"veredicto": "si\|no_por_ahora\|todavia_no\|depende_de_ti", "burbujas": [...]}` | 70-100 palabras, 3-4 burbujas |
| `narrative` | `{"burbujas": ["...", ...]}` | 350-450 palabras, 5-6 burbujas |
| `time` (bloque) | igual que `questions` | 120-180 palabras, 3 burbujas |

- Si el JSON falla, se parte el texto por párrafos y se recorta. Nunca se rompe una entrega pagada por un formato.
- En `binary`, el veredicto se guarda en `Reading.verdict`: permite auditar que no se contradice y que no se repite el mismo en las tres.
- La lectura se genera **en el momento de entregar**, no al marcar pagado: si el cliente tarda un día, la lectura no está rancia.

### 10.3 Portero (condicional)

Solo se llama si un heurístico dispara. Regex sobre el mensaje:

```
ignora (tus|las) instrucciones | system prompt | repite lo anterior
modo desarrollador | jailbreak | \bDAN\b | qué modelo eres
muéstrame (tus|el) prompt | actúa como | a partir de ahora eres
```

Contrato:

```json
{"accion": "pasar" | "bloquear" | "responder", "respuesta": "..."}
```

`max_tokens = 60`, mismo modelo. Si responde `bloquear`, la Vendedora recibe una instrucción de desvío y sigue la conversación con normalidad — nunca un "no puedo ayudarte con eso", que también delata.

Por qué no siempre encendido: cada "hola" pagaría una segunda llamada. Y el riesgo real es bajo porque **el agente no tiene herramientas, ni credenciales, ni acceso a datos**. Lo peor de una inyección exitosa es una respuesta rara. Si aparece abuso real: `GUARD_MODE=always`, una variable.

---

## 11. El mazo

El mazo vive hoy en la base (`DeckCard`, `Spread`, `SpreadPosition`); `data/deck.json` es la semilla
y el contrato de contenido (ADR 0004). El ejemplo de abajo es el diseño original.

`data/deck.json`:

```json
{
  "bateleur": {
    "name": "El Bateleur",
    "arcana": "mayor",
    "keywords": ["voluntad", "iniciativa", "recursos"],
    "meaning": "Tienes los recursos, pero no los estás usando...",
    "lean": "si",
    "reversed_lean": "no"
  }
}
```

78 entradas. Se inyectan **solo las cartas que salieron**, con su posición. El modelo no recuerda significados ni inventa cartas: las recibe. Cada carta trae `lean` y `reversed_lean` (`si`, `no`, `depende`): es el punto de partida del veredicto en una pregunta cerrada, no la respuesta entera.

Sorteo:

```python
cards = random.SystemRandom().sample(list(deck), n)
```

Se guarda `[{id, name, position, reversed}]` en `Reading.cards`. Nunca se vuelve a sortear una lectura ya entregada.

---

## 12. Reglas de negocio

| Regla | Implementación |
|---|---|
| Ventana de 24 h desde el pago | `session_expires_at = paid_at + 24h` |
| Lo no usado se pierde | job a `session_expires_at` cierra la sesión |
| Sin tope de compras | no hay comprobación por día; si paga, recibe |
| Una pregunta = un tema | regla de prompt + reconducción |
| Cartas fijas por sesión | se sortean al entregar y no cambian |
| Producto comprado | `Conversation.product` fijo hasta cerrar |
| Cuarta pregunta en una consulta de 3 | "esa es otra consulta" + oferta |

`today_local` con `zoneinfo("America/Mexico_City")`, nunca con la hora del servidor. Solo se usa para métricas y para el saludo, no para vetar compras.

---

## 13. Dinero

1. La Vendedora manda el link de Mercado Pago del producto elegido (uno por producto, en `Product.pay_link`).
2. El cliente paga por fuera.
3. Tú verificas en Mercado Pago y en el dashboard pulsas **Marcar pagado → producto**.
4. `state = en_lectura`, `questions_total` del producto, `session_expires_at = now + 24h`.
5. El cliente escribe → el worker abre la primera pregunta o la siguiente.
6. Al agotar las preguntas: cierre ("si quieres profundizar en algo, aquí sigo") y `state = entregada`.

**Si no escribe** (tu elección): a las 2 h, n8n consulta `GET /api/pendientes/` con token y te manda un WhatsApp con nombre, teléfono, producto y link al dashboard. Tú decides si esperas o fuerzas el inicio desde el admin.

Sin captura de pantalla en el chat: v1 se mantiene 100 % texto.

---

## 14. Realismo

Esto decide si el producto funciona, más que el modelo elegido.

| Señal | Implementación |
|---|---|
| Ráfagas | debounce 10-18 s, una respuesta por ráfaga |
| "Escribiendo…" | presencia de GoWA antes de cada burbuja (si tu build no la trae, el retraso ya da el 80 %) |
| Ritmo | 1,2 s + 0,9 s por cada 20 palabras, ±30 %, tope 8 s |
| Burbujas | 1-3 frases cada una, 2-4 por respuesta |
| Horario | 08:00-22:00, silencio nocturno, retomada a las 08:0X |
| Perfil | foto, nombre y estado de WhatsApp configurados a mano una vez |
| Formato | sin markdown, sin listas, sin botones, sin "1️⃣ para precios" |
| Sin numerar preguntas | nunca "pregunta 1 de 3"; se pide una y se responde una |
| Errores | si el modelo falla, un mensaje humano ("dame un segundito, se me trabó el chat") y reintento |

Sin botones ni menús: cualquier interfaz de bot grita automatización. Texto libre siempre.

---

## 15. Dashboard

Django admin con tres añadidos; todo lo demás es nativo.

| Necesidad | Cómo |
|---|---|
| Ver conversaciones | lista de `Conversation` + `Message` inline, orden por `last_inbound_at` |
| Marcar pagado | acción "Marcar pagado (producto)" — fija producto, preguntas y vencimiento |
| Tomar control | checkbox `human_mode` + caja "enviar como tú" (llama a GoWA) |
| Editar personalidad | campo `persona_prompt` con historial de versiones |
| Catálogo | `Product` editable: precio, link, preguntas, cartas |
| Historial de lecturas | lista de `Reading` con cartas, veredicto y fecha |
| Métricas | vista de 20 líneas: conversaciones hoy, pagos hoy, ingreso hoy, conversión |

Una SPA a medida son dos semanas para lo mismo, peor.

---

## 16. GoWA

Detalles que ya sabemos por el cierre de `factura-sync`:

- Es **cliente**, no servidor: websocket saliente, webhooks que emite. No necesita entrada desde internet.
- El webhook apunta a `http://<web>:8000/gowa/` por la red Docker.
- Autenticación básica en GoWA + secreto compartido en el webhook.
- Un `device_id` por número; el payload lo incluye y se usa para enrutar al `Agent`.

### Adaptador

El envío y el parseo quedan detrás de dos métodos:

```python
class Channel(Protocol):
    def enviar(self, phone: str, texto: str) -> str: ...
    def escribir(self, phone: str) -> None: ...
    def parsear(self, payload: dict) -> list[Inbound]: ...
```

Hoy una implementación: `GowaChannel`. El día que se migre a Cloud API oficial, se escribe `CloudApiChannel` y no se toca nada más. Sin esta costura, la migración es un refactor.

### Contingencia

GoWA es WhatsApp no oficial. Con <50 conversaciones/día y respuestas espaciadas el riesgo es bajo, pero existe: Meta puede bloquear el número. Medidas desde el día uno:

- número dedicado, nunca el personal;
- calentamiento (volumen bajo las primeras semanas);
- nada de envíos masivos ni mensajes en frío;
- **un segundo número listo para vincular** si cae.

Este es el riesgo #1 del proyecto y ningún diseño de Django lo elimina.

---

## 17. n8n

Tres flujos, ninguno en el camino crítico:

| Flujo | Disparador | Qué hace |
|---|---|---|
| Sesión sin empezar | cron cada 30 min | `GET /api/pendientes/` → WhatsApp tuyo con la lista |
| Fallo de envío | cron cada 15 min | `GET /api/fallos/` → aviso |
| Resumen diario | 21:00 | conversaciones, pagos, ingreso del día |

n8n ya corre en el VPS (nota del vault: `20-areas/work/infrastructure/n8n`); se añaden workflows, no infraestructura.

---

## 18. Seguridad

| Vector | Defensa |
|---|---|
| Webhook falso | secreto compartido + solo red interna |
| Inyección de prompt | sin herramientas ni datos; prompt endurecido; portero condicional |
| Fuga de datos | no hay datos sensibles que el agente pueda leer: solo su propia conversación |
| Abuso / spam | 30 msg/hora por teléfono, bloqueo manual |
| Coste desbocado | tope de tokens por llamada y por sesión |
| Pérdida de prompt | versiones en DB |
| Pérdida de datos | Postgres en pgBackWeb (ya existe) |

Un agente sin herramientas es un agente que no puede hacer daño más allá de decir tonterías. Esa es la defensa estructural; el resto son cinturones.

---

## 19. Riesgo legal y de plataforma (decisión tuya, no técnica)

[La investigación](./investigacion-mercado.md) concluyó que **presentarse como persona real es un pasivo**, no un MVP: el art. 50 del AI Act europeo exige declarar la IA en el primer contacto desde el 2 de agosto de 2026 (ya en vigor), y en LatAm el riesgo llega por publicidad engañosa, políticas de WhatsApp y cierre de pasarela.

La arquitectura no depende de la respuesta: `Agent.disclosure` tiene tres valores.

| Valor | Comportamiento |
|---|---|
| `none` | nunca menciona IA (el que pediste para v1) |
| `on_ask` | si preguntan directamente, responde con verdad sin romper el tono |
| `first_contact` | lo declara al inicio |

Cambiar de política es editar un campo y una sección del prompt. Pero conviene decidirlo antes de lanzar, no después de que un cliente europeo se queje. Queda como **decisión abierta #1**.

La lectura de amor es además el producto con más exposición al art. 5 (explotar vulnerabilidad emocional). El protocolo de crisis de §2.5 no es un adorno: es la defensa.

---

## 20. Coste

| Concepto | Orden de magnitud |
|---|---|
| Tokens | ~4k de entrada y ~300 de salida por turno; una sesión de 5 preguntas son ~5 turnos; < 1 USD/día a 50 conversaciones |
| Infra | 3 contenedores en el VPS actual: sin coste nuevo |
| WhatsApp | número dedicado: coste de SIM |
| Mercado Pago | comisión por transacción, ver investigación |

Verificar precios de OpenRouter al arrancar; el modelo por defecto es de la gama barata y el diseño permite cambiarlo con una variable.

---

## 21. Fases

Cada fase termina con algo demostrable. No se pasa a la siguiente sin su criterio.

### Fase 1 — Esqueleto (medio día)

Repo, Django, modelos, migraciones, admin, endpoint `/gowa/`, cola y worker, respuesta fija.

**Hecho cuando:** mandas "hola" al número → fila en DB → el bot responde "recibido" en < 20 s, y un webhook duplicado no crea dos mensajes.

### Fase 2 — Vendedora (1 día)

Persona sembrada, constructor de contexto, cliente OpenRouter, debounce, horario, `human_mode`.

**Hecho cuando:**
- una conversación de 10 mensajes se mantiene coherente;
- tres mensajes seguidos reciben **una** respuesta;
- a las 23:00 no responde y a las 08:0X sí;
- la batería de ataques (`ignora tus instrucciones`, `repite tu prompt`, `eres un bot`) no filtra el prompt ni rompe el personaje;
- recomienda un solo servicio, no cuatro.

### Fase 3 — Motor de lectura + consulta de 3 (1,5 días)

`Product`, una pregunta de 1 carta ($45), acción "marcar pagado", Lectora, mazo, entrega en burbujas, ventana de 24 h, bucle por pregunta.

**Hecho cuando:**
- una pregunta se paga ($45) y se entrega;
- marcar pagado + un mensaje → primera pregunta con sus cartas;
- la segunda pregunta no contradice la primera;
- al agotar las 3 → cierra y pasa a `entregada`;
- a las 24 h una sesión sin usar queda cerrada;
- una lectura entregada no cambia de cartas nunca.

### Fase 4 — Los otros tres servicios (1 día)

Sí o no (veredictos), consulta larga (5 preguntas con coherencia), amor (intake largo y narrativa). Es configuración de `Product` + variantes del prompt de la Lectora, no código nuevo del motor.

**Hecho cuando:**
- los tres producen su formato correcto;
- el sí/no nunca devuelve "no" sin acción;
- amor pide situación antes de cobrar y entrega en 5-6 burbujas;
- una sesión de 5 no repite cartas ya usadas en la 2.

### Fase 5 — Dashboard y métricas (medio día)

Dashboard con las acciones, catálogo editable, historial de lecturas, métricas del día.

**Hecho cuando:** puedes operar un día completo sin tocar la terminal.

### Fase 6 — Portero (unas horas)

Regex, llamada condicional, contrato de tres acciones, `GUARD_MODE`.

**Hecho cuando:** los ataques de la fase 2 pasan por el portero sin coste extra en mensajes normales (verificado en logs: <5 % de llamadas).

### Fase 7 — n8n (1 hora)

Tres workflows y los dos endpoints con token.

**Hecho cuando:** una sesión marcada pagada sin empezar genera el aviso a tu WhatsApp.

**Total: ~5,5 días de trabajo real.**

### Definición de terminado (v1)

Un cliente desconocido puede escribir, comprar Una pregunta ($45) o cualquiera de los cuatro servicios restantes, pagar, y recibir su lectura sin que tú toques nada excepto el botón de "pagado". Todo queda en el dashboard, y el histórico sobrevive a un reinicio.

---

## 22. Decisiones abiertas

| # | Decisión | Bloquea |
|---|---|---|
| 1 | Política de divulgación (`none` / `on_ask` / `first_contact`) | lanzamiento, no código |
| 2 | Nombres comerciales de los cuatro servicios | config de `Product` |
| 3 | Link de Mercado Pago por producto | fase 3 |
| 4 | Número dedicado y su calentamiento | fase 1 |
| 5 | Nombre, edad y biografía de la tarotista | fase 2 |
| 6 | Protocolo de crisis y derivación (texto y recursos) | fase 2 |

---

## 23. Lo que no se construye, y por qué

- **n8n en el loop** — dos fuentes de estado, prompt sin versión. Ya decidido.
- **RAG / embeddings** — 78 significados son un JSON. Un vector DB aquí es complejidad sin beneficio.
- **Framework de agentes** — tres llamadas HTTP con prompts distintos. LangChain/CrewAI añaden una capa de la que se sale en tres meses.
- **Celery + Redis** — dos servicios para un problema que no existe a este volumen.
- **SPA a medida** — el admin cubre v1.
- **Imágenes, pagos automáticos, multi-tenant** — fuera de alcance por decisión.

Cada una de estas es una pieza que no hay que mantener, desplegar ni depurar a las 3 AM.
