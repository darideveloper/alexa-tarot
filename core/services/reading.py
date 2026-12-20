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
    "frase_sola",
    "tension_label",
    "accion_label",
    "tendencia_disclaimer",
    "cierra",
    "lo_que_tiene_que_ver",
    "ahora_lo_que",
    "vamos_con",
    "si_nada_cambia",
    "length",
    "bubbles",
    "professional_advice",
    "third_party",
    "coverage",
    "gender",
    "tendencia_label",
    "verdict_phrase",
}
RETRY_ATTEMPTS = 3
ACTION_START = re.compile(
    r"(?<=[.!?])\s+(?=(?:hoy|esta semana|antes de)\b)", re.I
)


def _visible_segment(entry, reversed_):
    field = "image_description_reversed" if reversed_ else "image_description"
    desc = (entry.get(field) or "").strip()
    if not desc:
        return ""
    if desc[-1] not in ".!?":
        desc += "."
    return f"Lo visible: {desc} "


def _prompt_meaning(text):
    """Drop the deck's example action: the reader writes its own."""
    return ACTION_START.split((text or "").strip())[0]


def _length_gap(bubbles, kind, block):
    target = reading_guard.RANGES.get(block or kind)
    if target is None:
        return 0
    words = sum(len(bubble.split()) for bubble in bubbles)
    low, high = target[0], target[1]
    return low - words if words < low else max(0, words - high)


def _rank(issues, bubbles, kind, block):
    weights = {"professional_advice": 5, "third_party": 4, "coverage": 3}
    hard = sum(weights.get(issue.code, 0) for issue in issues)
    soft = sum(
        1 for issue in issues if issue.code not in weights and issue.code != "length"
    )
    return (hard, soft, _length_gap(bubbles, kind, block))


def _repair_prompt(issues, fresh=False):
    lines = [
        (
            "Escribe de nuevo la lectura completa con las palabras clave de cada "
            "carta y tu voz; no copies frases del mazo."
            if fresh
            else "Corrige tu lectura anterior. Devuelve el JSON completo con estos arreglos:"
        )
    ]
    for issue in issues:
        line = f"- {issue.message}"
        if issue.evidence:
            line += f" Texto: «{issue.evidence}»."
        lines.append(line)
    lines.append(
        "Parafrasea cada frase señalada: no la repitas ni la cambies solo de lugar. "
        "Mantén el mismo número de burbujas. No agregues secciones nuevas: "
        "si faltan palabras, desarrolla lo que ya está; si sobran, recorta."
    )
    return "\n".join(lines)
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
    synthesis: str = ""


def _instructions(kind, binary_ab=False):
    key = (
        "reading.instructions.binary_ab"
        if kind == "binary" and binary_ab
        else f"reading.instructions.{kind}"
    )
    return prompts.prompt_text(key)


def _usable_prompt(text):
    text = (text or "").strip()
    if not text or text.upper().startswith("PLACEHOLDER"):
        return ""
    return text


def _examples(agent):
    """The voice examples of the agent's deck, or the generic ones."""
    keys = []
    if agent is not None and agent.deck_id:
        keys.append(f"reading.examples.{agent.deck.slug}")
    keys.append("reading.examples")
    for key in keys:
        text = _usable_prompt(prompts.prompt_text(key))
        if text:
            return text
    return ""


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
    examples = _examples(agent)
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


def build_messages(
    question,
    cards,
    kind,
    prompt,
    history=(),
    catalog=None,
    client=None,
    compact=False,
    binary_ab=False,
):
    """Return the system prompt plus one user turn carrying history and cards."""
    if cards and catalog is None:
        raise ValueError("build_messages needs the deck catalog for drawn cards")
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
        if compact:
            key = "reversed_keywords" if card["reversed"] else "keywords"
            keywords = meaning.get(key) or []
            text = (
                "Claves: " + ", ".join(keywords) + "."
                if keywords
                else _prompt_meaning(meaning[field])
            )
        else:
            text = _prompt_meaning(meaning[field])
        lean = meaning["reversed_lean"] if card["reversed"] else meaning["lean"]
        positions.add(card["position"])
        visible = "" if compact else _visible_segment(meaning, card["reversed"])
        suffix = f" Tendencia: {lean}." if kind == "binary" and binary_ab else ""
        lines.append(
            f"- {card['name']} ({card['position']}, {orientation}): {visible}{text}{suffix}"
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
    if not time_block:
        lines += ["", _instructions(kind, binary_ab)]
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


NO_ES_SPLIT = re.compile(r"\b(no es)\b([^.!?]{0,90}),\s*es\b", re.I)


def _split_no_es(text):
    """Turn «no es X, es Y» into two sentences so the formula disappears."""
    return NO_ES_SPLIT.sub(lambda match: f"{match.group(1)}{match.group(2)}. Es", text)


def _drop_professional(text):
    """Remove a sentence that gives financial, legal or medical advice."""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    kept = [
        sentence
        for sentence in sentences
        if not any(pattern.search(sentence) for pattern in reading_guard.PROFESSIONAL)
    ]
    return " ".join(kept).strip()


def _soften(result):
    result.bubbles = [
        clean
        for bubble in result.bubbles
        if (clean := _split_no_es(_drop_professional(bubble))).strip()
    ]
    return result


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


SYNTHESIS_INSTRUCTION = (
    "Escribe el cierre de esta lectura: responde la pregunta del cliente en 2-3 "
    "frases, en un solo párrafo de texto plano, desde lo que muestran las cartas. "
    "Sin decir «la tendencia», sin veredicto seco, sin tarea ni consejo operativo; "
    "si algo no se ve claro, dilo con tus palabras desde las cartas."
)


def _synthesize(question, bubbles, prompt, model):
    """One closing bubble that answers the question; best-effort."""
    if not bubbles:
        return ""
    display = (
        "qué dicen las cartas sobre el pasado, el presente y el futuro"
        if question == TIME_QUESTION
        else question
    )
    lines = [
        f"Pregunta: {display}",
        "",
        "Lectura:",
        *bubbles,
        "",
        SYNTHESIS_INSTRUCTION,
    ]
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": "\n".join(lines)},
    ]
    try:
        text = llm.complete(messages, model=model)
    except Exception:
        return ""
    parsed = _parse(text, "questions")
    if parsed.bubbles:
        text = parsed.bubbles[0]
    return " ".join(text.split()).strip()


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
    binary_ab=False,
):
    """Ask the model for a reading; the caller supplies prompt and completion."""
    if kind not in KINDS:
        raise ValueError(f"unknown kind: {kind}")
    messages = build_messages(
        question,
        cards,
        kind,
        prompt,
        history,
        catalog=catalog,
        client=client,
        binary_ab=binary_ab,
    )
    time_block = question == TIME_QUESTION
    if complete is not None:
        text = complete(messages)
    else:
        text = llm.complete(messages, model=model)
    result = _soften(_parse(text, kind))
    if complete is None and retry:
        block = "time" if time_block else None
        issues = reading_guard.check(
            result.bubbles, cards, kind, catalog, block=block
        )
        for _ in range(RETRY_ATTEMPTS):
            if not any(issue.code in RETRY_CODES for issue in issues):
                break
            fresh = any(issue.code == "deck_copy" for issue in issues)
            if fresh:
                retry_messages = build_messages(
                    question,
                    cards,
                    kind,
                    prompt,
                    history,
                    catalog=catalog,
                    client=client,
                    compact=True,
                    binary_ab=binary_ab,
                ) + [{"role": "user", "content": _repair_prompt(issues, fresh=True)}]
            else:
                retry_messages = messages + [
                    {"role": "assistant", "content": text},
                    {"role": "user", "content": _repair_prompt(issues)},
                ]
            try:
                retry_text = llm.complete(retry_messages, model=model)
                retry_result = _soften(_parse(retry_text, kind))
            except llm.LlmError:
                break
            retry_issues = reading_guard.check(
                retry_result.bubbles,
                cards,
                kind,
                catalog,
                block=block,
            )
            if _rank(retry_issues, retry_result.bubbles, kind, block) < _rank(
                issues, result.bubbles, kind, block
            ):
                result, text, issues = retry_result, retry_text, retry_issues
        if trace is not None:
            trace["issues"] = [issue.code for issue in issues]
    if complete is None and retry and kind != "binary":
        result.synthesis = _synthesize(question, result.bubbles, prompt, model)
    if trace is not None:
        trace.update(
            {
                "messages": messages,
                "raw": text,
                "model": model,
                "synthesis": result.synthesis,
            }
        )
    return result
