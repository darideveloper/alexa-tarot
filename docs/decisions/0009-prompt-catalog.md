# Prompt catalog in the database

Decided: 2026-12-08

Because: prompts change often and must be edited without a deploy; the fixture is a seed and snapshot, not the runtime source.

Alternatives: fixture-first prompts; prompts in code; only Agent fields.

Consequence: Prompt/PromptVersion in the DB; admin validation, versions and restore; the engine resolves Prompt then Agent; dump_prompts/sync_prompts; the Agent page is a shortcut that writes Prompt.
