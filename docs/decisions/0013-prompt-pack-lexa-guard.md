# Prompt pack names Lexa only

Decided: 2026-12-25

Because: A pre-rename prompts sync from an unmerged branch reintroduced «Alexa» into the live DB, and nothing automated caught it.

Alternatives: Rely on close-time grep/review; rename live DB rows ad hoc per incident.

Consequence: `test_prompt_pack_never_names_alexa` guards the pack, rules, defaults and seed fixture; a stale pack fails tests before it can sync.
