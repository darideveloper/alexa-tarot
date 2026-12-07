"""Reading engine: a question and its drawn cards become bubbles.

The engine takes the prompt and the completion call as arguments, so it stays
DB-free and the suite never touches the network. Per-kind rules live in
docs/plan-arquitectura.md §10.2.
"""

import json
import re
from dataclasses import dataclass

from core.services import deck, llm

KINDS = ("questions", "binary", "narrative")
VERDICTS = ("si", "no_por_ahora", "todavia_no", "depende_de_ti")
ZERO_WIDTH = dict.fromkeys(map(ord, "\ufeff\u200b\u200c\u200d\u2060"))
STRING_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')
DEFAULT_PROMPT = (
    "Eres una tarotista mexicana. Lees las cartas y respondes en español, "
    "sin markdown, sin mencionar que eres una IA."
)
TIME_QUESTION = (
    "Explica qué dicen las cartas sobre el pasado, el presente y el futuro, "
    "una explicación por posición."
)


@dataclass
class Reading:
    bubbles: list[str]
    verdict: str = ""


VOICE = {
    "La otra persona": (
        "La otra persona se describe en tercera persona: lo que la carta muestra "
        "de cómo llega, nunca lo que siente, piensa, esconde o hará."
    ),
    "Hacia dónde va": (
        "Hacia dónde va se enuncia en condicional («si nada cambia»), nunca como "
        "sentencia."
    ),
}


def _instructions(kind):
    if kind == "binary":
        return (
            'Devuelve solo JSON: {"veredicto": "si|no_por_ahora|todavia_no|depende_de_ti", '
            '"burbujas": ["...", "..."]}. Responde en cuatro partes, una por burbuja: '
            "veredicto, carta y porqué, condición y acción. 2-4 burbujas. El veredicto "
            "parte de la tendencia de la carta (reversed_lean si está invertida). La "
            "tendencia es favorable a lo que el cliente desea; si la pregunta está en "
            "negativo, invierte la redacción, no la tendencia. 40-70 palabras, sin "
            "markdown."
        )
    if kind == "narrative":
        return (
            'Devuelve solo JSON: {"burbujas": ["...", "..."]}. 350-450 palabras, en '
            "5-6 burbujas, sin markdown."
        )
    return (
        'Devuelve solo JSON: {"burbujas": ["...", "..."]}. 80-120 palabras por '
        "pregunta, en 2-3 burbujas, sin markdown."
    )


def _usable_prompt(text):
    text = (text or "").strip()
    if not text or text.upper().startswith("PLACEHOLDER"):
        return ""
    return text


def system_prompt(agent):
    """The active agent's persona and reading rules, or the terminal fallback."""
    if agent is None:
        return DEFAULT_PROMPT
    parts = [_usable_prompt(agent.persona_prompt), _usable_prompt(agent.reading_prompt)]
    return "\n\n".join(part for part in parts if part) or DEFAULT_PROMPT


def _meaning(catalog, slug):
    try:
        return catalog[slug]
    except KeyError:
        raise deck.DeckError(f"unknown or inactive card: {slug}")


def build_messages(question, cards, kind, prompt, history=(), catalog=None):
    """Return the system prompt plus one user turn carrying history and cards."""
    if cards and catalog is None:
        catalog = deck.load()
    lines = []
    if history:
        lines.append("Historia de esta sesión:")
        for item in history:
            lines.append(f"- Pregunta anterior: {item['question']}")
            for bubble in item["bubbles"]:
                lines.append(f"  Respuesta anterior: {bubble}")
        lines.append("")
    lines += [f"Pregunta: {question}", "", "Cartas:"]
    positions = set()
    for card in cards:
        meaning = _meaning(catalog, card["id"])
        orientation = "invertida" if card["reversed"] else "derecha"
        if card["position"] == "La otra persona":
            field = "other_reversed_meaning" if card["reversed"] else "other_meaning"
        else:
            field = "reversed_meaning" if card["reversed"] else "meaning"
        text = meaning[field]
        lean = meaning["reversed_lean"] if card["reversed"] else meaning["lean"]
        positions.add(card["position"])
        lines.append(
            f"- {card['name']} ({card['position']}, {orientation}): {text} "
            f"Tendencia: {lean}."
        )
    voice = [VOICE[position] for position in VOICE if position in positions]
    if voice:
        lines += [""] + voice
    lines += ["", _instructions(kind)]
    return [{"role": "system", "content": prompt}, {"role": "user", "content": "\n".join(lines)}]


def _paragraphs(text):
    parts = [part.strip() for part in text.replace("\r\n", "\n").split("\n\n")]
    if len(parts) == 1:
        parts = [part.strip() for part in text.splitlines()]
    return [part for part in parts if part]


def _body(text):
    body = text.translate(ZERO_WIDTH).strip()
    if body.startswith("```"):
        body = body[3:].lstrip()
        if body[:4].lower() == "json":
            body = body[4:].lstrip()
    if body.endswith("```"):
        body = body[:-3].rstrip()
    return body


def _load(body):
    try:
        return json.loads(body, strict=False)
    except json.JSONDecodeError:
        return None


def _repair(body):
    if body.endswith("}") and body.count("[") > body.count("]"):
        return body[:-1] + "]" + body[-1]
    if body.endswith("]") and body.count("{") > body.count("}"):
        return body + "}"
    return body


def _quoted(body):
    match = re.search(r'"burbujas"\s*:\s*\[(.*?)(?:\]|$)', body, re.S)
    if match is None:
        return None
    bubbles = []
    for raw in STRING_RE.findall(match.group(1)):
        try:
            value = json.loads(f'"{raw}"')
        except json.JSONDecodeError:
            value = raw
        value = str(value).strip()
        if value:
            bubbles.append(value)
    return bubbles


def _parse(text, kind):
    body = _body(text)
    data = _load(body)
    if data is None:
        data = _load(_repair(body))
    if isinstance(data, dict) and isinstance(data.get("burbujas"), list):
        raw = data["burbujas"]
        bubbles = [str(bubble).strip() for bubble in raw if str(bubble).strip()]
        verdict = ""
        if kind == "binary" and data.get("veredicto") in VERDICTS:
            verdict = data["veredicto"]
        return Reading(bubbles, verdict)
    bubbles = _quoted(body)
    if bubbles is None:
        if '"burbujas"' in body or body[:1] in ("{", "["):
            return Reading([])
        return Reading(_paragraphs(text))
    return Reading(bubbles)


def read(
    question,
    cards,
    kind,
    *,
    prompt,
    history=(),
    complete=None,
    model=None,
    trace=None,
    catalog=None,
):
    """Ask the model for a reading; the caller supplies prompt and completion."""
    if kind not in KINDS:
        raise ValueError(f"unknown kind: {kind}")
    messages = build_messages(question, cards, kind, prompt, history, catalog=catalog)
    if complete is not None:
        text = complete(messages)
    else:
        text = llm.complete(messages, model=model)
    if trace is not None:
        trace.update({"messages": messages, "raw": text, "model": model})
    return _parse(text, kind)
