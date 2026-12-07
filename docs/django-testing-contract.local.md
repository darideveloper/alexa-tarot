---
source: templates://django/django-testing-contract.local.md
version: 2026-12-07+local
---

# django-testing-contract — Project Overrides

> Project-specific additions for `django-testing-contract.md`. This file is never overwritten by `pull.sh`.

## §2.6 CI — deviations from the template

| What | Template (§2.6) | Here |
|---|---|---|
| Trigger | `on: [push, pull_request]` | `push: branches: [main]` + `pull_request` — a branch push with an open PR fired two runs and mailed twice. A push to a branch with no PR is audited when the PR opens |
| `actions/checkout` | `actions/checkout@v4` | `actions/checkout@v5` — v4 is forced onto the deprecated Node 20 runtime |
| Scanner | `osv-scanner-action@v2.7.0` | `osv-scanner-action@v2.7.1` |
| Dependency graph | direct pins only, transitives resolved by the scanner | every installed package pinned, so the audited graph is the shipped graph |

Branch protection stays as the template prescribes (`test-contract-guard` required): `deps-audit` was
red for 30 consecutive runs without blocking a merge, so it is advisory until someone requires it.

`deps-audit` resolves transitive dependencies itself. `idna` (through `requests` → `urllib3`) resolved
to 3.9.0 while pip installs 3.21, so the audit failed on every push from 2026-12-04 to 2026-12-07
(PYSEC-2026-215, patched at 3.15). `requirements.txt` now pins every installed package, direct and
transitive, so the graph the scanner audits is the graph pip installs; a new upstream release cannot
silently change it. Bump a pin explicitly when you upgrade.

### Upstream — not fixable in this repo

`agent-docs` (`templates://django/django-testing-contract.md`) still ships the old trigger,
`checkout@v4` and the unguarded `deps-audit`, so every project pulled from it inherits the same
trap. Separate task in that repo: same trigger, same action bumps, and a line telling the project to
pin transitive dependencies or scan a lock file.
