"""Reading engine: a question and its drawn cards become bubbles.

The engine takes the prompt and the completion call as arguments, so it stays
DB-free and the suite never touches the network. Per-kind rules live in
docs/plan-arquitectura.md §10.2.
"""

import json
import re
from dataclasses import dataclass

from core.services import deck, llm, prompts, reading_guard

KINDS = ("questions", "binary", "narrative")
VERDICTS = ("si", "no_por_ahora", "todavia_no", "depende_de_ti")
VERDICT_ALIASES = {
    "no_por_ayuda": "no_por_ahora",
    "no_por_por_ahora": "no_por_ahora",
    "por_ahora_no": "no_por_ahora",
    "no": "no_por_ahora",
    "aun_no": "todavia_no",
    "aún_no": "todavia_no",
    "depende": "depende_de_ti",
    "sí": "si",
}
RETRY_CODES = {
    "deck_copy",
    "no_es_x_es_y",
    "length",
    "professional_advice",
    "third_party",
    "coverage",
}
RETRY_PROMPT = (
    "Reescribe la lectura: no copies frases del mazo, parafrasea con tus palabras, "
    "no uses la fórmula «no es X, es Y» y cumple el rango de palabras del producto. "
    "Respeta los límites de la persona: no des consejo financiero, legal ni médico; "
    "no leas sentimientos de terceros. Cubre cada posición de la tirada."
)
ZERO_WIDTH = dict.fromkeys(map(ord, "\ufeff\u200b\u200c\u200d\u2060"))
STRING_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')
DEFAULT_PROMPT = (
    "Eres una tarotista mexicana. Lees las cartas y respondes en español, "
    "sin markdown, sin mencionar que eres una IA."
)
TIME_QUESTION = prompts.DEFAULTS["reading.instructions.time"]


@dataclass
class Reading:
    bubbles: list[str]
    verdict: str = ""


def _instructions(kind):
    return prompts.prompt_text(f"reading.instructions.{kind}")


def _usable_prompt(text):
    text = (text or "").strip()
    if not text or text.upper().startswith("PLACEHOLDER"):
        return ""
    return text


def system_prompt(agent):
    """The active prompts, the agent fallback, or the terminal fallback."""
    if agent is None:
        return DEFAULT_PROMPT
    parts = [
        _usable_prompt(prompts.prompt_text("agent.persona", agent)),
        _usable_prompt(prompts.prompt_text("agent.reading", agent)),
    ]
    base = "\n\n".join(part for part in parts if part)
    if not base:
        return DEFAULT_PROMPT
    examples = _usable_prompt(prompts.prompt_text("reading.examples"))
    if examples:
        base = f"{base}\n\nEjemplos de voz:\n{examples}"
    return base


def _meaning(catalog, slug):
    try:
        return catalog[slug]
    except KeyError:
        raise deck.DeckError(f"unknown or inactive card: {slug}")


def _client_lines(client):
    labels = (
        ("Nombre", "name"),
        ("Nacimiento", "birthdate"),
        ("Producto", "product"),
        ("Situación", "situation"),
        ("Resumen", "summary"),
    )
    lines = [
        f"- {label}: {client[key]}"
        for label, key in labels
        if client.get(key) not in (None, "")
    ]
    return ["Hechos del cliente:"] + lines if lines else []


def _normalize_verdict(value):
    text = str(value or "").strip().lower()
    if text in VERDICTS:
        return text
    return VERDICT_ALIASES.get(text, "")


def _sanitize_history(bubble):
    text = bubble
    for _, pattern, _ in reading_guard.BANNED:
        text = pattern.sub("", text)
    return " ".join(text.split()).strip()


def build_messages(question, cards, kind, prompt, history=(), catalog=None, client=None):
    """Return the system prompt plus one user turn carrying history and cards."""
    if cards and catalog is None:
        catalog = deck.load()
    lines = []
    if client:
        facts = _client_lines(client)
        if facts:
            lines += facts + [""]
    time_block = question == TIME_QUESTION
    if history:
        lines.append("Historia de esta sesión:")
        for item in history:
            previous = (
                "Lectura del bloque de tiempo"
                if item["question"] == TIME_QUESTION
                else item["question"]
            )
            lines.append(f"- Pregunta anterior: {previous}")
            for bubble in item["bubbles"]:
                clean = _sanitize_history(bubble)
                if clean:
                    lines.append(f"  Respuesta anterior: {clean}")
        lines.append("")
    if time_block:
        lines.append(
            "Pregunta: Lectura del bloque de tiempo (pasado, presente, futuro)."
        )
    else:
        lines.append(f"Pregunta: {question}")
    lines += ["", "Cartas:"]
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
    if time_block:
        lines += [
            "",
            "Instrucción del bloque de tiempo:",
            prompts.prompt_text("reading.instructions.time"),
        ]
    voice = []
    if "La otra persona" in positions:
        voice.append(prompts.prompt_text("reading.voice.other_person"))
    if "Hacia dónde va" in positions:
        voice.append(prompts.prompt_text("reading.voice.toward"))
    voice = [entry for entry in voice if entry]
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
        if kind == "binary":
            verdict = _normalize_verdict(data.get("veredicto"))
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
    client=None,
    retry=True,
):
    """Ask the model for a reading; the caller supplies prompt and completion."""
    if kind not in KINDS:
        raise ValueError(f"unknown kind: {kind}")
    messages = build_messages(
        question, cards, kind, prompt, history, catalog=catalog, client=client
    )
    if complete is not None:
        text = complete(messages)
    else:
        text = llm.complete(messages, model=model)
    result = _parse(text, kind)
    if complete is None and retry:
        issues = reading_guard.check(
            result.bubbles, cards, kind, result.verdict, catalog
        )
        if any(issue.code in RETRY_CODES for issue in issues):
            retry_messages = messages + [
                {"role": "system", "content": RETRY_PROMPT}
            ]
            try:
                retry_text = llm.complete(retry_messages, model=model)
                retry_result = _parse(retry_text, kind)
            except llm.LlmError:
                retry_result = None
            if retry_result is not None:
                retry_issues = reading_guard.check(
                    retry_result.bubbles,
                    cards,
                    kind,
                    retry_result.verdict,
                    catalog,
                )
                if len(retry_issues) < len(issues):
                    result, text, issues = retry_result, retry_text, retry_issues
        if trace is not None:
            trace["issues"] = [issue.code for issue in issues]
    if trace is not None:
        trace.update({"messages": messages, "raw": text, "model": model})
    return result
