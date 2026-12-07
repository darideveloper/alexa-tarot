# Reading lab in the admin

Decided: 2026-12-06

Because: checking the drawn cards, the DB prompt and the model against real data needed either the
WhatsApp path or the terminal, and neither shows what the operator sees.

Alternatives: terminal-only `manage.py chat` (saves nothing), a standalone page outside Unfold, or a
lab that calls OpenRouter on every draw.

Consequence: `Spread > Laboratorio` is the only lab door; it draws, chats and saves `Reading` rows
with `conversation=NULL`, has a no-cost mode, and shares `reading.read` with the WhatsApp path.
