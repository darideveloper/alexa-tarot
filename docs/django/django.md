---
created: 2026-12-04
tags:
  - django
  - tarot
  - docs
type: area-note
status: active
source: /develop/docs/django (template, synced 2026-12-05)
---

# Django docs — alexa-tarot

Subset of the reusable Django template copied for this project on 2026-12-04. Everything here
lives in `docs/django/` so the relative `./file.md` links resolve as in the source vault.

Adoption decisions taken with the project plan ([plan-arquitectura.md](../plan-arquitectura.md)):

| Decision | Value |
|---|---|
| Admin theme | Django Unfold (`project/admin_base.py` + explicit sidebar navigation in `settings.py`) |
| API | Plain Django JSON views — no DRF |
| Local dev | `dev.sh` + portless **and** `worktree-new.sh` / `worktree-done.sh` |
| Admin language | Spanish (`django-i18n-es-admin.md`) |
| Seed data | No fixtures loader — the persona is saved in the dashboard on first save, catalog in the dashboard |
| Media | Local/Whitenoise only; no S3, no images in v1 |

Placeholders: `project` = project package, `<APP_LABEL>` = domain app, `<MODEL>` = model. The plan's
container command uses `config.wsgi`; pick `config` or `project` at `startproject` time and keep it
consistent in `settings.py`, `urls.py`, `wsgi.py` and the Dockerfile.

## Setup order

1. [Project Setup](./django-project-setup.md) — `requirements.txt` (Unfold lines uncommented,
   DRF/storage/fixtures lines dropped), venv, `startproject`, `startapp`, git, `.env.*`, `settings.py`,
   `urls.py`, validation. Master doc.
2. [Security Baseline](./django-security-baseline.md) — pins, checklists, Coolify rules.
3. [Model Definitions](./django-model-definitions.md) — admin-visible texts. Spanish variant applies,
   see the i18n doc's checklist.
4. [Unfold Admin](./django-unfold-admin.md) — deps, `UNFOLD` dict, sidebar template, `admin_base.py`,
   `base_site.html`, static assets.
5. [Testing Contract](./django-testing-contract.md) — `manage.py test` only, `IS_TESTING` isolation,
   `guard.sh` + CI job. Replaces everything pytest.
6. [Spanish Admin](./django-i18n-es-admin.md) — `LANGUAGE_CODE=es`, Spanish labels, `es` locale.
7. [Admin Filters](./django-admin-filters.md) — canonical `<APP_LABEL>/admin_filters.py`, state/product
   /date filters, permission-scoped hiding.
8. [Local Subdomain Setup](./django-local-subdomain-setup.md) — tmux + portless `dev.sh`.
9. [Worktrees](./django-worktrees.md) — `worktree-new.sh` / `worktree-done.sh`, sibling `.localhost`
   URLs, the AGENTS.md block.

## Deliberately not copied

| Doc | Why |
|---|---|
| `django-drf.md` | Only two read-only n8n endpoints; plain views |
| `django-fixtures.md` | No fixtures loader (decision above) |
| `django-media-storage.md` | No media in v1; static via Whitenoise |
| `django-redis.md` | Plan rejects Redis/Celery; queue is a Postgres table |
| `django-excel-export.md` | No exports requested |
| `django-bruno.md` | No API collection to maintain |
| `django-cloudflare-tunnel.md` | Webhook arrives over the internal Docker network |
| `django-image-copy-link.md` | No images |
| `stripe-*.md`, `django-artworks-mockups.md` | Worked examples for another project |

Links to these docs inside the copied files were converted to plain text (hub portability rule), so
nothing here is a broken wikilink. If one is adopted later, copy it back in and restore the links.
