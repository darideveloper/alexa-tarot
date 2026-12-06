# Plan — deck and spreads configurable in the admin

Status: planned · 2026-12-05
Card: #16493 `deck-admin`
Depends on: `tarot-deck` (done) and `reading-service-flows` (#16484, done and merged in `6c95016`).

This plan moves the deck and the spread layout out of code and JSON into the database, so the
operator can manage both from Django admin. It does **not** touch the AI integration: the reading
engine keeps receiving cards and returning bubbles exactly as it does today.

## Base already merged

`reading-service-flows` landed `core/services/catalog.py`, an immutable `SERVICES` dict with the
five services, their question count and their draws, and rewrote `chat` and
`draw(positions, exclude=...)` on top of it. The sibling worktree is gone.

This card **replaces `catalog.py` with database rows**:

1. The five `Service` specs become five `Spread` rows with `SpreadPosition` slots.
2. `catalog.py` is deleted; `chat` lists active spreads and keeps its per-service flow.
3. `CatalogTests` is replaced by the spread/model tests; `DrawTests`,
   `ChatCommandTests` and the LLM tests are ported without changing their behaviour.

## Goal

After this card:

- The 78 cards live in `DeckCard`, seeded from `data/deck.json`, and are editable in the admin.
- The five spreads live in `Spread` + `SpreadPosition`; positions, labels, order and question slot
  are editable.
- Each `Product` points at its `Spread`; the free sample is a `Spread` flagged `is_sample`.
- The five services are `Product` rows created and edited in the admin; this card seeds the layouts,
  not the catalog.
- `deck.draw` reads the database and can draw one question's positions or the whole spread.
- `manage.py deck`, `manage.py draw` and `manage.py chat` work against the database.
- `data/deck.json` is only a fixture/seed source; it is no longer read at runtime.

## Approved decisions

- One deck only; no `Deck` model.
- Keywords are two text fields separated by commas, not raw JSON.
- The sample is a `Spread` with `is_sample=True` (partial unique constraint).
- `Product.cards_main` and `Product.cards_other` are dropped; `SpreadPosition` is the only source
  of truth for card counts.
- Cards and spreads are deactivated (`active=False`), never deleted from the admin.
- Initial content arrives through a data migration; `seed_deck` creates missing rows by default and
  only overwrites with `--force`; it is never run on every deploy.
- Products are not seeded by this card: the operator creates them in the admin and assigns a spread.
- No draw simulator in the admin.
- Written plan first; implementation after approval.

## Out of scope

- Reading delivery (`Job.DELIVER`), prompts, Lectora, OpenRouter and the worker.
- Several decks, card images, rich text, version rollback, bulk multi-field editing.
- A readable rendering of `Reading.cards` in the admin; the JSON stays as it is.
- Behavioural policy (24 h window, sample once, debounce, business hours) stays in code.
- `Reading` schema and the shape of `Reading.cards` (`{id, name, position, reversed}`).

## Data model

Constants `SUITS`, `RANKS` and `LEANS` move to `core/constants.py` (or to the model module) because
`core/services/deck.py` will import `core.models`; keeping them in `deck.py` would create a cycle.
Admin-visible labels stay Spanish; identifiers and docstrings stay English.

### DeckCard

| Field | Type | Notes |
|---|---|---|
| `slug` | `SlugField(unique=True)` | Immutable after create; `Reading.cards` stores it |
| `name` | `CharField(80)` | Spanish public name |
| `arcana` | `CharField(choices)` | `mayor` / `menor` |
| `suit` | `CharField(choices, blank=True)` | Only minors |
| `rank` | `CharField(choices, blank=True)` | Only minors |
| `number` | `PositiveSmallIntegerField(null=True)` | Only majors, 0–21 |
| `keywords` | `TextField(blank=True)` | Comma-separated |
| `reversed_keywords` | `TextField(blank=True)` | Comma-separated |
| `meaning` | `TextField()` | Upright text |
| `reversed_meaning` | `TextField()` | Reversed text |
| `lean` | `CharField(choices)` | `si` / `no` / `depende` |
| `reversed_lean` | `CharField(choices)` | `si` / `no` / `depende` |
| `active` | `BooleanField(default=True)` | Soft delete |

- `clean()` enforces the coherence the JSON validator enforces today: major with number 0–21 and no
  suit/rank; minor with suit and rank and no number; non-empty text fields; leans in `LEANS`.
- `CheckConstraint` for `arcana` and for both leans; cross-field coherence stays in `clean()`.
- Helper `keyword_list` / `reversed_keyword_list` split on commas, trim and drop empties.
- No `ArrayField`: the suite runs on SQLite.

### Spread

| Field | Type | Notes |
|---|---|---|
| `slug` | `SlugField(unique=True)` | `muestra`, `sino`, `consulta`, `larga`, `amor` |
| `name` | `CharField(80)` | Spanish |
| `description` | `TextField(blank=True)` | Optional operator note |
| `kind` | `CharField(choices)` | `questions` / `binary` / `narrative`; the sample is `questions` |
| `is_sample` | `BooleanField(default=False)` | Partial unique: at most one |
| `active` | `BooleanField(default=True)` | Soft delete |

`clean()`: a sample has exactly one position in slot 1 and `kind="questions"`; a spread cannot mix
slot 0 with slot ≥1; question slots are contiguous from 1; a narrative spread has every position in
slot 0 and `kind="narrative"`. `kind` is what lets `chat` call `reading.read` without a `Product`.

The inline caveat: `Spread.clean()` cannot see positions typed in an unsaved formset, because the
model form is validated before the inline formset is saved. The sample and contiguity checks that
need the positions therefore live in `SpreadPositionInline`'s formset `clean` (or in
`SpreadAdmin.save_related`), and `Spread.clean()` validates only persisted rows.

### SpreadPosition

| Field | Type | Notes |
|---|---|---|
| `spread` | `FK(Spread, related_name="positions", on_delete=CASCADE)` | |
| `order` | `PositiveSmallIntegerField()` | 1..N |
| `label` | `CharField(80)` | `pasado`, `La otra persona`, … |
| `question_index` | `PositiveSmallIntegerField()` | `0` narrative; `1..N` questions |

`unique_together = [("spread", "order")]`. Labels are snapshotted into `Reading.cards`, so renaming
one never rewrites history.

### Product

- Add `spread = FK(Spread, null=True, blank=True, on_delete=PROTECT)`.
- `clean()`: every active product needs a spread; `Product.kind` must equal `spread.kind`; for
  `kind="questions"`/`"binary"`, `questions == max(question_index)`; for `kind="narrative"`,
  `questions == 0` and every position is slot 0. This is what keeps `Product.questions` and the
  layout from drifting apart.
- Drop `cards_main` and `cards_other`.
- `clean()` runs through the admin form, not on a bare `save()`. The existing test
  `core.tests…test_product_add_post_creates_product` posts the two dropped fields and no spread: it
  must create a `Spread` and post its id in the same step that drops the fields, or the admin add
  path goes red.

### Reading

The schema does not change. `cards` already stores `{id, name, position, reversed}`; the position
label is the snapshot. The stale `help_text` (it still says `{id, name, position}`) is corrected to
name `reversed`. No FK to `Spread` in v1.

## Admin

All admins inherit `project.admin_base.ModelAdminUnfoldBase`; new strings go to Spanish labels and,
if they are Unfold-only, to `locale/es/LC_MESSAGES/django.po` + `compilemessages`.

- `DeckCardAdmin`: list `name`, `arcana`, `suit`, `rank`, `active`; filters `arcana`, `suit`,
  `active`; search `name`, `slug`; `slug` readonly on change; delete disabled
  (`has_delete_permission → False`); actions “Desactivar” / “Reactivar”; fieldsets by arcana;
  help text explaining that the slug never changes.
- `SpreadAdmin`: list `name`, `kind`, `is_sample`, `active`, position count; inline
  `SpreadPositionInline` (tabular, `ordering = ("order",)`, `extra = 0`); delete disabled; actions
  to activate/deactivate.
- `ProductAdmin`: add `spread` to the form, `list_select_related = ("agent", "spread")`, filter by
  spread.
- Sidebar: new section “Mazo” with “Cartas” and “Tiradas”. `Producto` stays under “Configuración”.
- No simulator, no drag-and-drop; order is an integer.

## Service refactor

`core/services/deck.py` keeps its public surface where possible:

- `_catalog()` queries `DeckCard.objects.filter(active=True)` and returns the same dict shape as
  today (`name`, `keywords` as a list, `meaning`, `reversed_meaning`, `lean`, `reversed_lean`, …).
  No cache: web and worker are separate processes, and 78 rows per draw is irrelevant at this
  volume.
- `load()` returns `_catalog()`; `card(slug)` looks up the catalog and raises `DeckError` if the
  slug is missing or inactive.
- `positions(spread, question_index=None)` returns the labels for a `Spread` or spread slug,
  filtered by slot when `question_index` is given.
- `draw(positions, rng=None, exclude=())` keeps the merged signature and behaviour: unique cards,
  never from `exclude`, `DeckError` if there are not enough cards left.
- Add `draw_spread(spread, question_index=None, exclude=(), rng=None)` as the convenience used by
  `chat` and, later, by the delivery job.
- `core/services/catalog.py` is deleted. Its five `Service` specs move to `Spread` +
  `SpreadPosition`; `chat` lists active spreads, reads `Spread.kind` for `reading.read` and takes the
  question count from the maximum slot.
- `SHAPES` is removed from `deck.py`; `manage.py draw --shape` resolves an active `Spread` by slug.
  Its `--shape` cannot keep a static `choices=` built from `SHAPES`: query active spreads in
  `add_arguments` or drop the fixed choices, and turn an unknown slug into a `CommandError`.
- `DeckError` remains the only config/data error. An empty deck raises a clear message pointing to
  the data migration.

`core/services/reading.py` and `core/services/llm.py` do not change: the reading engine still calls
`deck.card(id)` per drawn card (now backed by the database), builds the same prompt with the same
lean/voice rules, and calls `llm.complete` with the same payload. `llm.complete` keeps
`reasoning=False` for every kind, as the merged tests assert; this card does not revisit that
decision.

## Migrations and commands

1. Schema migration: `DeckCard`, `Spread`, `SpreadPosition`, `Product.spread`; remove
   `cards_main`/`cards_other`; constraints.
2. Data migration: read `data/deck.json` and insert the 78 cards; insert the five spreads with
   their `kind`, positions and question slots. The mapping is hardcoded inside the migration: do not
   import `deck.SHAPES` or `catalog.SERVICES`, because p4 removes both and a fresh database would
   then fail to migrate.
3. `seed_deck`: creates the cards and spreads that are missing by slug and reports the counts. It
   never overwrites edited content and never changes `active` unless run with `--force`, which is the
   deliberate reset path. Never run on deploy.
4. `check_deck`: validates the database (coherence, spreads without positions, sample uniqueness,
   orphan products). Counts are over **all rows**, active plus inactive: deactivating a card is a
   supported operation, so 78 total is the invariant, not 78 active; fewer than 78 active is a
   warning because draws can run out of cards. Usable in CI and from `start.sh` if desired, without
   writing.

`start.sh` keeps running `makemigrations --check`; the schema, seed and help-text migrations are
committed.

## Tests

- `DeckTests` / `DrawTests` move to `TestCase` with a `setUpTestData` that seeds the JSON through a
  helper; `data/deck.json` remains the canonical fixture. The duplicate-key rejection moves to the
  fixture loader used by the seed, so a duplicated slug still fails before touching the DB.
- Model tests: invalid arcana/suit/rank/lean, major/minor coherence, duplicate order, two samples,
  mixed slots, narrative with slot 1, spread `kind` against its slots, and `Product.kind` against
  `Spread.kind`.
- Service tests: draw by spread/question slot, `exclude`, not enough cards, inactive cards ignored,
  unknown spread.
- Admin smoke tests: registry, readonly slug, delete disabled, inline saves positions, and the
  product add form creates a product only when a spread is assigned.
- Command tests: `deck`, `draw --shape`, `chat --fake` against the database, including the
  `chat` LLM-error line.
- LLM regression: `LlmClientTests` and `ReadingCoreTests` stay unchanged and green; they prove the
  prompt content and the `llm.complete` payload did not move when the deck went to the database.
- `CatalogTests` disappears with `catalog.py`; its five-service assertions become spread/model
  tests so the counts (1, 3, 5, 7, 6) are still pinned against the seeded spreads.
- Django runner only; no pytest and no network.

## Acceptance criteria

- `migrate` leaves 78 cards, 5 spreads and their positions without manual steps.
- A `Product` can be created or edited in the admin only when its spread and question count agree,
  and `Product.kind` matches `Spread.kind`.
- Editing a meaning in the admin changes what `manage.py deck` prints and what a new draw sends to
  the reading engine; an already delivered `Reading` is untouched.
- Deactivating a card removes it from new draws; a reading that cites it still resolves.
- `Product.questions` cannot disagree with its spread slots.
- `chat --fake` runs the five services from the database.
- The full suite passes with `venv/bin/python manage.py test`.

## Risks

- **In-flight branch**: `catalog.py` and the new `draw` signature are uncommitted. This plan depends
  on that merge; implementing before it duplicates work.
- **Immutable ids**: renaming a slug after readings exist breaks history. The admin makes it
  readonly; the seed upserts by slug.
- **Validation bypass**: `save()` does not call `full_clean()`. The admin does; the seed and any
  script must call it explicitly, and DB constraints cover what can be expressed in SQL.
- **Migrations in production**: the data migration reads `data/deck.json`, which the Dockerfile
  copies; if the file is removed later, the migration stops working on a fresh database.
- **N+1**: `reading.build_messages` calls `deck.card` once per card; acceptable (≤ 7 queries), but
  load the catalog once if it ever shows up in a profile.

## Estimate

| Task | Time |
|---|---|
| Models, constants move, constraints, schema migration | 3 h |
| Admin (3 registrations, inline, sidebar, Spanish) | 4 h |
| Service refactor (`load`, `card`, `positions`, `draw_spread`) | 3 h |
| Data migration + `seed_deck` + `check_deck` | 3 h |
| Tests new and migrated | 4 h |
| **Total** | **~1,5–2 days** |

## Implementation order

1. Models (including `Spread.kind`), constants move, schema migration; update the product admin
   test payload.
2. `seed_deck` + data migration for the 78 cards and five spreads.
3. Admin for cards and spreads; sidebar entries.
4. Deck service and console commands (deck, draw, chat) on the database.
5. `Product.spread` validation in the admin.
6. `check_deck`, `Reading.cards` help text and the test migration.

Each step leaves the suite green; steps 1 and 2 do not need the reading engine.
