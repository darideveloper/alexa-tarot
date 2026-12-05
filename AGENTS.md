# alexa-tarot

<!-- daridev:start -->
- odoo_project: alexa-tarot
- odoo_stage_done: Sprint Complete
- card_tag: django
- card_tag_extra: ai
- deploy_url: skip
<!-- daridev:end -->

Tarotista por WhatsApp: Django receives GoWA webhooks, sells a consultation, delivers it in
text and remembers each client. Architecture and phases: `docs/plan-arquitectura.md`. Setup
guides: `docs/django/` (subset of the reusable template; see its index).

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
targeted runs, e.g. `venv/bin/python manage.py test core.tests.WebhookTests.test_duplicate_webhook_is_idempotent --verbosity=2`
— do not use pytest nodeids (`-k`).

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
- **Channel:** GoWA parsing and sending live only in `core/services/gowa.py`. Everything else works
  on `Inbound` / phone numbers. Empty `GOWA_BASE_URL` = dry run (logged, not sent).
- **Env contract:** any add/rename/delete of an `os.getenv(...)` key in `project/settings.py` must
  update `.env.dev.example` and `.env.prod.example` in the same change. `manage.py check_env` enforces it.
- **Migrations:** commit them; `start.sh` runs `makemigrations --check`, so a missing one fails the deploy.

## Workflow

Board: Odoo project `alexa-tarot`. The phase skills are global (`~/.agents/skills/daridev-*`),
invoked as `/daridev-*`; this file only carries the config they read.

- Phases: `/daridev-plan` → `/daridev-pair` → `/daridev-review` → `/daridev-archive`, with
  `daridev-status` closing each one.
- Memory: `docs/records/` (`spec.md`, `log.md`, `evidence/`), created by the phase that first needs it.
- Lasting decisions: one ADR per file in `docs/decisions/NNNN-<slug>.md`.

## Docs

`docs/django/django.md` is the index of the copied Django guides (project-setup, security baseline,
Unfold, testing contract, Spanish admin, admin filters, portless dev loop, worktrees). Links to
guides we did not adopt were converted to plain text; if one is adopted later, copy it back in.

## Git Worktrees

One checkout per branch, all runnable at once (`main` → `https://alexa-tarot.localhost`,
sibling `../alexa-tarot-<branch>` → `https://alexa-tarot-<branch>.localhost`). Runbook:
`docs/django/django-worktrees.md`.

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
