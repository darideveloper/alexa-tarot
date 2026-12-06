---
created: 2026-12-06
tags:
  - django
  - tarot
  - docs
type: local-notes
status: active
---

# Django docs — alexa-tarot (project decisions)

Vendored set installed on 2026-12-06 from `agent-docs` (base + every layer), so all relative links
resolve. Vendored `django-*.md` files are read-only: project decisions live here.

Adoption decisions taken with the project plan ([plan-arquitectura.md](./plan-arquitectura.md)):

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

Guides that were skipped in v1 (DRF, fixtures, media storage, redis, excel export, bruno, cloudflare
tunnel, image copy link, stripe worked examples) are now present in `docs/` for link resolution, but
the decisions above still stand: adopted on demand, not by default.
