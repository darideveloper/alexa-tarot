# alexa-tarot

<!-- daridev:start -->
- odoo_project: alexa-tarot
- odoo_stage_done: Sprint Complete
- card_tag: django
- card_tag_extra: ai
- deploy_url: skip
<!-- daridev:end -->

Tarotista por WhatsApp: Django receives GoWA webhooks, sells a consultation, delivers it in
text and remembers each client. Architecture plan and phases: `docs/plan-arquitectura.md`.
Current-state map: `docs/arquitectura-actual.md`. Setup guides: `docs/django.md` indexes the vendored
reusable template; project decisions for it live in `docs/django.local.md`.

Stack decisions already made: Django 5.2 + Postgres, Django Unfold admin (Spanish), plain JSON
views (no DRF), one Postgres `jobs` table + one `manage.py worker` (no Redis/Celery), GoWA and
OpenRouter behind `core/services/`.

## Commands

```bash
./dev.sh                                  # portless URL + web + worker in tmux
venv/bin/python manage.py test --verbosity=2
venv/bin/python manage.py worker          # long-running queue consumer
venv/bin/python manage.py worker --once   # one job, for debugging
venv/bin/python manage.py check_env
```

## Testing — Django only

Canonical runner: `venv/bin/python manage.py test [--verbosity=2]`. Use Django test labels for
targeted runs, e.g. `venv/bin/python manage.py test core.tests.test_channel.WebhookTests.test_duplicate_webhook_is_idempotent --verbosity=2`
— do not use pytest nodeids (`-k`). Tests live in `<app>/tests/` as `test_*.py`, one file per
concern; shared fixtures go in `tests/helpers.py`. Never a bare `<app>/tests.py`.

Allowed bases/helpers: `django.test.TestCase`, `django.test.RequestFactory`, `django.test.override_settings`,
`django.core.management.call_command`, and stdlib helpers (`unittest.mock`, `json`, `Decimal`).

**Banned:** `pytest`, `pytest-django`, `conftest.py`, `pytest.ini`/`.pytest.ini`, `setup.cfg` with
`[tool:pytest]`, `pyproject.toml` with `[tool.pytest]`, and any `import pytest` / `from pytest` /
`@pytest.*` in `*.py`. Enforced by `.opencode/commands/guard.sh` and CI job `test-contract-guard`.

## Conventions

- **Language:** code, identifiers and docstrings in English; every admin-visible string
  (`verbose_name`, `help_text`, choices, `Meta`) in Spanish. `LANGUAGE_CODE = "es"`.
- **Admin UI language:** Unfold-only strings live in `locale/es/LC_MESSAGES/django.po`
  (Django's own Spanish catalog is not touched). After editing it, run
  `venv/bin/python manage.py compilemessages -l es` and commit the `.mo` — the
  production image has no gettext.
- **Admin:** every model admin inherits `project.admin_base.ModelAdminUnfoldBase`. Sidebar links
  are explicit in `UNFOLD["SIDEBAR"]["navigation"]` (settings.py) — add an entry when adding a model.
- **Queue:** enqueue through `core/services/queue.py`; `Job` rows are the only queue. The partial
  unique index `one_pending_per_kind` is what debounces a burst — do not drop it.
- **Channel:** GoWA parsing and sending live only in `core/channels/gowa.py`. Everything else works
  on `Inbound` / phone numbers. Empty `GOWA_BASE_URL` = dry run (logged, not sent).
- **Packages:** models live in `core/models/` by domain (`agent`, `deck`, `commerce`, `conversation`,
  `reading`) and channel adapters in `core/channels/`; both are packages inside the `core` app, not
  separate apps.
- **Env contract:** any add/rename/delete of an `os.getenv(...)` key in `project/settings.py` must
  update `.env.dev.example` and `.env.prod.example` in the same change. `manage.py check_env` enforces it.
- **Migrations:** commit them; `start.sh` runs `makemigrations --check`, so a missing one fails the deploy.

## Architecture map — read it, keep it current

`docs/arquitectura-actual.md` is the current-state map: context, layers, the WhatsApp and reading
paths, deck, LLM, dashboard, data model, conversation states, deployment and the gap matrix. It is
not the plan (`docs/plan-arquitectura.md`) nor the work order (`docs/records/spec.md`).

- **Read it before** planning, implementing, reviewing or explaining anything that touches the
  webhook, the queue/worker, the deck/catalog, the reading engine or LLM, the admin/dashboard, the
  models, or the deployment. If a task crosses one of those seams, start from the map.
- **Update it in the same change** whenever the architecture moves: a model, a service, an endpoint,
  a dashboard action, a job kind, worker behaviour, the deck source, an external integration, or a
  phase that finally gets wired. A change that makes a diagram false is not finished.
- **Keep the format**: solid arrow = implemented, dashed = planned or not wired, `❌`/`⚠️` = real
  gap. The status tables, the connection matrix and the 8-slide script must match the code.
- **Validate** every new or edited Mermaid block (render it with `npx -y @mermaid-js/mermaid-cli`
  or the editor preview) before closing the turn. If code and doc disagree, fix the doc or the code
  in that same turn; never leave the contradiction for later.

## Workflow

Board: Odoo project `alexa-tarot`. The phase skills are global (`~/.agents/skills/daridev-*`),
invoked as `/daridev-*`; this file only carries the config they read.

- Phases: `/daridev-plan` → `/daridev-pair` → `/daridev-review` → `/daridev-archive`, with
  `daridev-status` closing each one.
- Memory: `docs/records/` (`spec.md`, `log.md`, `evidence/`), created by the phase that first needs it.
- Lasting decisions: one ADR per file in `docs/decisions/NNNN-<slug>.md`.
- Card text: team-facing, repo-relative paths only (no `/mnt`, `/home`, `/tmp`), `dev` evidence
  surface, `role:` per step, `Requires:` in text and `depend_on_ids`, subtasks stay empty. See
  ADR 0005.

## Docs

`docs/django.md` is the hub for the vendored Django guides (project-setup, security baseline,
Unfold, testing contract, Spanish admin, admin filters, portless dev loop, worktrees; every other
layer is vendored too so cross-links resolve). Vendored `docs/django-*.md` are read-only and
overwritten by `docs/pull`; project decisions belong in `docs/django.local.md`.

## Git Worktrees

One checkout per branch, all runnable at once (`main` → `https://alexa-tarot.localhost`,
sibling `../alexa-tarot-<branch>` → `https://alexa-tarot-<branch>.localhost`). Runbook:
`docs/django-worktrees.md`.

- Siblings only, in the same session; never nest a worktree inside the main checkout.
- Create: `git status` clean first, then `./worktree-new.sh ../alexa-tarot-<slug> <branch> [base]`,
  `cd` in, `./dev.sh`. It creates a fresh `venv` (never symlink) and copies `.env` / `.env.dev`.
- With OpenCode's `worktree_create`, the tree arrives without the gitignored files: copy `.env` and
  `.env.dev` from the canonical checkout and create the fresh `venv` before the first command.
  `worktree-new.sh` does all three in one step. Re-copy `.env.dev` whenever a key is added to the
  canonical checkout — the sibling keeps the old copy. `.env.prod` stays in the canonical checkout.
- Finish: `./worktree-done.sh ../alexa-tarot-<slug> [into]` merges `--no-ff`, stops on conflicts,
  then removes the worktree and deletes the branch.
- Postgres is shared (`DB_NAME=alexa_tarot`): migrate from one sibling at a time. Tests always use
  sqlite (`IS_TESTING`), so they never touch it.
- Stop the dev server before `git worktree remove`.
