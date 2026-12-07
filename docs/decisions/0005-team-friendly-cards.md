# Team-friendly card text

Decided: 2026-12-06

Because: the cards were written for the author's machine and memory — local runs, `.env.dev`,
"your phone", "you approved", `local` evidence and decisions held outside the card. A teammate
opening one card could not start without the author.

Decision:

- Card text is written for a teammate: `Problem`, `Done when`, `Out of scope`, `Touched`,
  `Requires`, `Steps`. Full detail is preferred over the 10-line brief cap for these cards.
- `Steps` keep the `daridev` suffix `— [agent|you]`; a `role:` field names `backend`, `infra`,
  `qa`, `po` or `operator`.
- `Requires:` is visible text and the matching Odoo `depend_on_ids` link.
- No absolute machine paths (`/mnt/…`, `/home/…`, `/tmp/…`, `C:\…`). Repo-relative paths are
  allowed, including `venv/bin/python` and `.env.dev`.
- Evidence surfaces say `dev`, never `local`.
- Subtasks stay tracking only: empty description, status in `state`, detail in the parent `Steps`.
- Tags stay per `daridev-odoo`: `django` + `ai` + `agent`; `next:you` only while the next open step
  is `[you]`.
- The info card is a 10-line reference card with a link to `docs/arquitectura-actual.md`; no
  `Steps`.
- No prices, client data, phone numbers, emails or secrets in cards.

Alternatives: keep `local`; use the role as the step suffix; write full briefs into subtasks.
Rejected because they break the shared contract or duplicate the parent.

Consequence: future card writes follow this. A card that says `local`, carries an absolute path or
omits the role is a defect. The 11 open parent cards and the 4 done cards were converted on
2026-12-06.
