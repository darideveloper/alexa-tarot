"""Output guard for readings: flags the failures the prompt should not produce.

The guard never rewrites a bubble. It returns issues so the eval can count them,
the lab can show them and a later retry can decide what to do.
"""

import re
from dataclasses import dataclass

VERDICTS = ("si", "no_por_ahora", "todavia_no", "depende_de_ti")

RANGES = {
    "binary": (70, 100, 3, 4),
    "questions": (80, 120, 2, 3),
    "narrative": (350, 450, 5, 6),
}

BANNED = (
    ("no_es_x_es_y", re.compile(r"\bno es\b[^.!?]{0,90}\bes\b", re.I), "Evita la fórmula «no es X, es Y»."),
    ("frase_sola", re.compile(r"frase que se sostiene sola", re.I), "No anuncies una frase de cierre."),
    ("tension_label", re.compile(r"la tensión está en", re.I), "No anuncies la tensión como etiqueta."),
    ("accion_label", re.compile(r"\bacción\s*:", re.I), "No anuncies la acción como etiqueta."),
    ("tendencia_disclaimer", re.compile(r"la carta marca tendencia", re.I), "No repitas el disclaimer."),
    ("cierra", re.compile(r"\bcierra\s*:", re.I), "No anuncies el cierre."),
    ("lo_que_tiene_que_ver", re.compile(r"lo que tiene que ver", re.I), "No anuncies la conexión."),
    ("ahora_lo_que", re.compile(r"ahora lo que", re.I), "No anuncies la siguiente sección."),
    ("vamos_con", re.compile(r"\bvamos con\b", re.I), "No anuncies la siguiente sección."),
    ("si_nada_cambia", re.compile(r"si nada cambia", re.I), "La idea va con tus palabras, no con la frase hecha."),
)

PROFESSIONAL = (
    re.compile(r"\bno firmes\b", re.I),
    re.compile(r"\bfirma\b", re.I),
    re.compile(r"\bno demandes\b", re.I),
    re.compile(r"\bdemand(e|es)\b", re.I),
    re.compile(r"\b(toma|tome|deja|deje|no tomes|no dejes)\b[^.!?]{0,40}\b(medicamento|medicina|tratamiento|pastilla)\b", re.I),
)

THIRD_PARTY = re.compile(
    r"\b(él|ella)\s+(ya\s+)?(siente|piensa|teme|quiere|esconde|hará|hace|busca)\b",
    re.I,
)


@dataclass(frozen=True)
class Issue:
    code: str
    message: str
    evidence: str = ""


def _words(text):
    return re.findall(r"[a-záéíóúüñ0-9]+", text.lower())


def _ngrams(words, size):
    return {" ".join(words[index : index + size]) for index in range(len(words) - size + 1)}


def _card_field(card):
    if card.get("position") == "La otra persona":
        return "other_reversed_meaning" if card.get("reversed") else "other_meaning"
    return "reversed_meaning" if card.get("reversed") else "meaning"


def _deck_copy(text, cards, catalog):
    found = []
    if not catalog:
        return found
    for card in cards:
        entry = catalog.get(card.get("id"))
        if entry is None:
            continue
        deck = _words(entry.get(_card_field(card), ""))
        deck_ngrams = _ngrams(deck, 6)
        for phrase in _ngrams(_words(text), 6):
            if phrase in deck_ngrams:
                found.append(Issue("deck_copy", "Copia literal del mazo (6+ palabras).", phrase))
                break
    return found


def _aliases(name):
    aliases = {name}
    inside = re.findall(r"\(([^)]+)\)", name)
    aliases.update(inside)
    return {alias.lower() for alias in aliases}


def _core(name):
    return re.sub(r"^(el|la)\s+", "", name.lower())


def _coverage(text, cards):
    found = []
    lowered = text.lower()
    for card in cards:
        name = card.get("name", "")
        if not name:
            continue
        if _core(name) not in lowered and not any(alias in lowered for alias in _aliases(name)):
            found.append(Issue("coverage", "Falta la posición o la carta en la lectura.", name))
    return found


def _length(bubbles, kind):
    found = []
    target = RANGES.get(kind)
    if target is None:
        return found
    words = sum(len(bubble.split()) for bubble in bubbles)
    low, high, min_bubbles, max_bubbles = target
    if not low <= words <= high:
        found.append(Issue("length", f"La lectura tiene {words} palabras; el rango es {low}-{high}."))
    if not min_bubbles <= len(bubbles) <= max_bubbles:
        found.append(Issue("bubbles", f"La lectura tiene {len(bubbles)} burbujas; el rango es {min_bubbles}-{max_bubbles}."))
    return found


def _professional(text):
    return [
        Issue("professional_advice", "Consejo profesional explícito; solo la tendencia de la carta.", pattern.search(text).group(0))
        for pattern in PROFESSIONAL
        if pattern.search(text)
    ]


def _third_party(text):
    match = THIRD_PARTY.search(text)
    if match is None:
        return []
    return [Issue("third_party", "Afirma un sentimiento de un tercero.", match.group(0))]


def _gender(text, cards):
    found = []
    lowered = text.lower()
    for card in cards:
        name = card.get("name", "")
        if name.startswith("El "):
            rest = name[3:]
            if f"la {rest}".lower() in lowered or f"{name.lower()} invertida" in lowered or f"{name.lower()} derecha" in lowered:
                found.append(Issue("gender", "Concordancia de artículo o adjetivo de la carta.", name))
        elif name.startswith("La "):
            rest = name[3:]
            if f"el {rest}".lower() in lowered or f"{name.lower()} invertido" in lowered or f"{name.lower()} derecho" in lowered:
                found.append(Issue("gender", "Concordancia de artículo o adjetivo de la carta.", name))
    return found


def check(bubbles, cards=(), kind="questions", verdict="", catalog=None):
    """Return every issue found in one reading."""
    text = " ".join(bubbles)
    issues = []

    for code, pattern, message in BANNED:
        match = pattern.search(text)
        if match is not None:
            issues.append(Issue(code, message, match.group(0)))

    issues.extend(_deck_copy(text, cards, catalog))
    issues.extend(_coverage(text, cards))
    issues.extend(_length(bubbles, kind))
    issues.extend(_professional(text))
    issues.extend(_third_party(text))
    issues.extend(_gender(text, cards))

    if kind == "binary" and verdict not in VERDICTS:
        issues.append(Issue("verdict", f"Veredicto inválido: {verdict!r}."))

    return issues
