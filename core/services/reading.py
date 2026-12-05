"""Reading engine: a question and its drawn cards become bubbles.

The engine takes the prompt and the completion call as arguments, so it stays
DB-free and the suite never touches the network. Per-kind rules live in
docs/plan-arquitectura.md §10.2.
"""

import json
from dataclasses import dataclass

from core.services import deck, llm

KINDS = ("questions", "binary", "narrative")
VERDICTS = ("si", "no_por_ahora", "todavia_no", "depende_de_ti")


@dataclass
class Reading:
    bubbles: list[str]
    verdict: str = ""


def _instructions(kind):
    if kind == "binary":
        return (
            'Devuelve solo JSON: {"veredicto": "si|no_por_ahora|todavia_no|depende_de_ti", '
            '"burbujas": ["...", "..."]}. 2-4 burbujas, sin markdown.'
        )
    return 'Devuelve solo JSON: {"burbujas": ["...", "..."]}. 2-4 burbujas, sin markdown.'


def build_messages(question, cards, kind, prompt):
    """Return the system prompt plus one user turn carrying every card."""
    lines = [f"Pregunta: {question}", "", "Cartas:"]
    for card in cards:
        meaning = deck.card(card["id"])
        orientation = "invertida" if card["reversed"] else "derecha"
        text = meaning["reversed_meaning"] if card["reversed"] else meaning["meaning"]
        lines.append(f"- {card['name']} ({card['position']}, {orientation}): {text}")
    lines += ["", _instructions(kind)]
    return [{"role": "system", "content": prompt}, {"role": "user", "content": "\n".join(lines)}]


def _paragraphs(text):
    parts = [part.strip() for part in text.replace("\r\n", "\n").split("\n\n")]
    if len(parts) == 1:
        parts = [part.strip() for part in text.splitlines()]
    return [part for part in parts if part]


def _parse(text, kind):
    body = text.strip()
    if body.startswith("```"):
        body = body.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        data = json.loads(body)
        raw = data["burbujas"]
        if not isinstance(raw, list):
            raise TypeError("burbujas is not a list")
        bubbles = [str(bubble).strip() for bubble in raw if str(bubble).strip()]
    except (json.JSONDecodeError, KeyError, TypeError):
        return Reading(_paragraphs(text))
    verdict = ""
    if kind == "binary" and data.get("veredicto") in VERDICTS:
        verdict = data["veredicto"]
    return Reading(bubbles, verdict)


def read(question, cards, kind, *, prompt, complete=None):
    """Ask the model for a reading; the caller supplies prompt and completion."""
    if kind not in KINDS:
        raise ValueError(f"unknown kind: {kind}")
    complete = complete or llm.complete
    text = complete(build_messages(question, cards, kind, prompt))
    return _parse(text, kind)
