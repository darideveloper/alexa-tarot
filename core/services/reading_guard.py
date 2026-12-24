"""Output guard for readings: flags the failures the prompt should not produce.

The guard never rewrites a bubble. It returns issues so the eval can count them,
the lab can show them and a later retry can decide what to do.
"""

import re
from dataclasses import dataclass

RANGES = {
    "binary": (40, 140, 2, 5),
    "questions": (50, 160, 2, 4),
    "time": (90, 220, 3, 3),
    "narrative": (250, 550, 4, 7),
}

BANNED = (
    ("no_es_x_es_y", re.compile(r"\bno es\b[^.!?]{0,90}\bes\b", re.I), "Evita la fórmula «no es X, es Y»; dilo en dos frases positivas."),
    ("frase_sola", re.compile(r"frase que se sostiene sola", re.I), "No anuncies una frase de cierre."),
    ("tension_label", re.compile(r"la tensión está en", re.I), "No anuncies la tensión como etiqueta."),
    ("accion_label", re.compile(r"\bacción\s*:", re.I), "No anuncies la acción como etiqueta."),
    ("tendencia_disclaimer", re.compile(r"la carta marca tendencia", re.I), "No repitas el disclaimer."),
    ("cierra", re.compile(r"\bcierra\s*:", re.I), "No anuncies el cierre."),
    ("lo_que_tiene_que_ver", re.compile(r"lo que tiene que ver", re.I), "No anuncies la conexión."),
    ("ahora_lo_que", re.compile(r"ahora lo que", re.I), "No anuncies la siguiente sección."),
    ("vamos_con", re.compile(r"\bvamos con\b", re.I), "No anuncies la siguiente sección."),
    ("si_nada_cambia", re.compile(r"si nada cambia", re.I), "La idea va con tus palabras, no con la frase hecha."),
    ("tendencia_label", re.compile(r"\btendencia\b", re.I), "No uses la palabra «tendencia» en ninguna forma; di lo que ves en las cartas."),
    ("verdict_phrase", re.compile(r"\bse inclina a (un )?(sí|no)\b|\bse inclina a que (sí|no)\b", re.I), "No declares el sí o el no con esa fórmula; deja que la lectura lo diga desde las cartas."),
    ("disclaimer", re.compile(r"\bno es consejo\b|\bsolo leo cartas\b", re.I), "No incluyas descargos («solo leo cartas», «no es consejo»); responde desde las cartas sin disclaimer."),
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
GENDERED_FEM = re.compile(
    r"\b(esposa|esposita|novia|mujer|ella|mamá|madre|hija|hermana)\b", re.I
)
GENDERED_MASC = re.compile(
    r"\b(esposo|marido|novio|hombre|él|papá|padre|hijo|hermano)\b", re.I
)
PRONOUN_FEM = re.compile(r"\bella\b", re.I)
PRONOUN_MASC = re.compile(r"\bél\b", re.I)

THIRD_PARTY_DENIED = re.compile(
    r"\b(no\s+(me\s+)?(habla|dice|sé|sabemos|afirmo|veo)|"
    r"sin\s+(pensar|mirar|contar|saber))\b",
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
        visual_field = (
            "image_description_reversed" if card.get("reversed") else "image_description"
        )
        for field in {_card_field(card), visual_field}:
            deck_ngrams = _ngrams(_words(entry.get(field, "")), 12)
            hit = next(
                (p for p in _ngrams(_words(text), 12) if p in deck_ngrams), None
            )
            if hit is not None:
                found.append(Issue("deck_copy", "Copia literal del mazo (12+ palabras).", hit))
                break
    return found


def _aliases(name):
    base = re.sub(r"\s*\([^)]*\)", "", name).strip()
    aliases = {name, base}
    inside = re.findall(r"\(([^)]+)\)", name)
    aliases.update(inside)
    return {alias.lower() for alias in aliases if alias}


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
        delta = words - high if words > high else low - words
        direction = "Recorta" if words > high else "Agrega"
        found.append(
            Issue(
                "length",
                f"La lectura tiene {words} palabras; el rango es {low}-{high}. "
                f"{direction} {delta}. Apunta a {(low + high) // 2}.",
            )
        )
    if not min_bubbles <= len(bubbles) <= max_bubbles:
        noun = "burbuja" if len(bubbles) == 1 else "burbujas"
        found.append(
            Issue(
                "bubbles",
                f"La lectura tiene {len(bubbles)} {noun}; el rango es "
                f"{min_bubbles}-{max_bubbles}.",
            )
        )
    return found


def _professional(text):
    return [
        Issue("professional_advice", "Consejo profesional explícito; solo la tendencia de la carta.", pattern.search(text).group(0))
        for pattern in PROFESSIONAL
        if pattern.search(text)
    ]


def _third_party(text):
    for match in THIRD_PARTY.finditer(text):
        start = max(text.rfind(sep, 0, match.start()) for sep in ".!?")
        before = text[start + 1 : match.start()]
        if THIRD_PARTY_DENIED.search(before):
            continue
        return [
            Issue("third_party", "Afirma un sentimiento de un tercero.", match.group(0))
        ]
    return []


def _gender_assumption(text, question):
    found = []
    if PRONOUN_FEM.search(text) and not GENDERED_FEM.search(question or ""):
        found.append(
            Issue(
                "gender_assumption",
                "Usas «ella» sin antecedente en la pregunta; di «tu pareja» o «esa persona».",
                "ella",
            )
        )
    if PRONOUN_MASC.search(text) and not GENDERED_MASC.search(question or ""):
        found.append(
            Issue(
                "gender_assumption",
                "Usas «él» sin antecedente en la pregunta; di «tu pareja» o «esa persona».",
                "él",
            )
        )
    return found


def _gender(text, cards):
    found = []
    lowered = text.lower()
    for card in cards:
        name = card.get("name", "")
        if name.startswith("El "):
            rest = name[3:]
            wrong = (f"la {rest}", f"{name} invertida", f"{name} derecha")
        elif name.startswith("La "):
            rest = name[3:]
            wrong = (f"el {rest}", f"{name} invertido", f"{name} derecho")
        else:
            continue
        match = next((item for item in wrong if item.lower() in lowered), None)
        if match is not None:
            found.append(
                Issue("gender", "Concordancia de artículo o adjetivo de la carta.", match)
            )
    return found


def check(bubbles, cards=(), kind="questions", catalog=None, block=None, question=""):
    """Return every issue found in one reading."""
    text = " ".join(bubbles)
    issues = []

    for code, pattern, message in BANNED:
        match = pattern.search(text)
        if match is not None:
            issues.append(Issue(code, message, match.group(0)))

    issues.extend(_deck_copy(text, cards, catalog))
    issues.extend(_coverage(text, cards))
    issues.extend(_length(bubbles, block or kind))
    issues.extend(_professional(text))
    issues.extend(_third_party(text))
    issues.extend(_gender(text, cards))
    issues.extend(_gender_assumption(text, question))

    return issues
