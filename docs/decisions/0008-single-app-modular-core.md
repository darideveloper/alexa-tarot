# One Django app, packages by domain

Decided: 2026-12-06

Because: ten models, one team and one deployable share one lifecycle; a Django app per slice
would reset the migration history, rewrite the admin URLs and permissions, and add no boundary
the imports do not already give.

Alternatives: separate apps per slice (deck, channel, reading) — deferred until a second
deployable, a second team or a channel with its own models exists; one flat module — rejected
because it hides the channel seam.

Consequence: models live in `core/models/` by domain, channel adapters in `core/channels/`, tests in
`core/tests/`; the deck is the first extraction candidate, and multi-channel identity
(`Conversation.channel` + `external_id`) is a separate card.
