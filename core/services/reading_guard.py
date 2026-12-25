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
    ("verdict_phrase", re.compile(r"\bse inclina\w* (a|hacia)\b", re.I), "No declares inclinaciones («se inclina a…»); di lo que ves en las cartas."),
    ("depende_de_ti", re.compile(r"\bdepende de ti\b", re.I), "Di la ambigüedad desde las cartas («no lo veo claro en las cartas»), no con «depende de ti»."),
    ("disclaimer", re.compile(r"\bno es (un |una )?(consejo|recomendación)\b|\bno una recomendación\b|\bsolo leo cartas\b|\bconsúltalo? con (alguien|un experto|un profesional)\b|\bla carta no (me )?dice\b|\blas cartas no aseguran\b", re.I), "No incluyas descargos («solo leo cartas», «no es consejo»); responde desde las cartas sin disclaimer."),
    ("instruction_echo", re.compile(r"\bcon las condiciones actuales\b|\bno es un destino\b", re.I), "No repitas las palabras de la instrucción de voz; dilo con la imagen de la carta."),
    ("colloquialism", re.compile(r"\ba lo loco\b|\bpasó de la raya\b|\bno cuaja\b|\bde volada\b|\bchido\b", re.I), "Evita coloquialismos marcados; tono cuidado."),
    ("no_x_sino_y", re.compile(r"\bno (?!solo\b)[\wáéíóúüñ]+(?:[,\s]\w+){0,7} sino\b", re.I), "Evita la fórmula «no X sino Y»; dilo en positivo."),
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
            deck_ngrams = _ngrams(_words(entry.get(field, "")), 6)
            hit = next(
                (
                    p
                    for p in _ngrams(_words(text), 6)
                    if p in deck_ngrams and not _sanctioned(p)
                ),
                None,
            )
            if hit is not None:
                found.append(Issue("deck_copy", "Copia literal del mazo (6+ palabras).", hit))
                break
    return found


SANCTIONED_PHRASES = (
    "esto quiere decir que",
    "esto quiere decir",
    "esto habla de",
    "a mí me suena",
    "en las cartas",
    "puede ser",
    "yo veo en las cartas",
)


def _sanctioned(gram):
    return any(gram in phrase or phrase in gram for phrase in SANCTIONED_PHRASES)


MULETILLAS = ("no lo veo claro", "a mí me suena", "puede ser que")


def _session_repeat(text, history):
    if not history:
        return []
    past_text = " ".join(history).lower()
    lowered = text.lower()
    for phrase in MULETILLAS:
        if phrase in lowered and past_text.count(phrase) + lowered.count(phrase) > 2:
            return [
                Issue(
                    "session_repeat",
                    f"La muletilla «{phrase}» ya se usó antes en esta sesión; varía la fórmula.",
                    phrase,
                )
            ]
    past = set()
    for bubble in history:
        past |= _ngrams(_words(bubble), 5)
    hit = next(
        (g for g in _ngrams(_words(text), 5) if g in past and not _sanctioned(g)),
        None,
    )
    if hit is not None:
        return [
            Issue(
                "session_repeat",
                "Repite una frase de una respuesta anterior de esta sesión; reformúlala.",
                hit,
            )
        ]
    return []


VISUAL_ABSTRACT = (
    "nubes de paso",
    "ruido",
    "chispa",
    "culpa",
    "miedo",
    "soledad",
    "dependencia",
    "tensión",
    "presión",
    "euforia",
)
VISUAL_MARKERS = (
    "esto quiere decir",
    "esto habla de",
    "esto sugiere",
    "a mí me suena",
    "habla de",
)


def _segment(text, card):
    lowered = text.lower()
    core = _core(card.get("name", ""))
    idx = lowered.find(core) if core else -1
    if idx < 0:
        return ""
    seg = lowered[idx:]
    cut = len(seg)
    for marker in VISUAL_MARKERS:
        j = seg.find(marker)
        if j > 0:
            cut = min(cut, j)
    return seg[:cut]


def _visual_claim(text, cards):
    for card in cards:
        seg = _segment(text, card)
        if not seg:
            continue
        hits = [
            word
            for word in VISUAL_ABSTRACT
            if re.search(r"\b" + re.escape(word) + r"\b", seg)
        ]
        if len(hits) >= 2:
            return [
                Issue(
                    "visual_claim",
                    "Atribuyes a lo visible algo que no se ve en la carta; descríbelo con sus elementos.",
                    ", ".join(hits),
                )
            ]
    return []


STOPWORDS = {
    "para", "como", "esta", "esto", "sobre", "entre", "hacia", "desde",
    "tiene", "donde", "cuando", "mientras",
}


def _content_words(text):
    return {w for w in _words(text) if len(w) >= 4 and w not in STOPWORDS}


def _visual_anchor(text, cards, catalog):
    if not catalog:
        return []
    for card in cards:
        entry = catalog.get(card.get("id"))
        if entry is None:
            continue
        field = "image_description_reversed" if card.get("reversed") else "image_description"
        desc_words = _content_words(entry.get(field, ""))
        if not desc_words:
            continue
        seg_words = _content_words(_segment(text, card))
        if len(seg_words) < 6:
            continue
        if len(desc_words & seg_words) < 2:
            return [
                Issue(
                    "visual_anchor",
                    "Lo visible que describes no coincide con la descripción verificada de la carta; descríbela con sus elementos.",
                    card.get("name", ""),
                )
            ]
    return []


VERDICT_PHRASES = {
    "si": ("la respuesta es sí",),
    "no_por_ahora": ("no por ahora",),
    "todavia_no": ("todavía no",),
}


def _verdict_integration(text, kind, verdict):
    if kind != "binary" or not verdict:
        return []
    phrases = VERDICT_PHRASES.get(verdict, ())
    lowered = text.lower()
    if phrases and not any(p in lowered for p in phrases):
        return [
            Issue(
                "verdict_integration",
                "El veredicto del campo no aparece dicho en la lectura; intégralo en una burbuja.",
                verdict,
            )
        ]
    return []


HORIZON_RE = re.compile(r"(\d+)\s*(años|meses|semanas|días)", re.I)


def _horizon(bubbles, question, kind):
    if kind != "narrative" or not bubbles:
        return []
    match = HORIZON_RE.search(question or "")
    if not match:
        return []
    last = bubbles[-1].lower()
    if match.group(1) not in last and match.group(2).lower() not in last:
        return [
            Issue(
                "horizon_missing",
                "La pregunta trae un plazo y la última posición no lo nombra; nómbralo ahí.",
                match.group(0),
            )
        ]
    return []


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
        Issue("professional_advice", "Consejo profesional explícito; solo lo que muestra la carta.", pattern.search(text).group(0))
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
    match = re.search(r"\bpara no sentirse\b", text, re.I)
    if match:
        start = max(text.rfind(sep, 0, match.start()) for sep in ".!?")
        before = text[start + 1 : match.start()]
        if not THIRD_PARTY_DENIED.search(before):
            return [
                Issue("third_party", "Afirma un sentimiento de un tercero.", match.group(0))
            ]
    return []


VERDICT_LANGUAGE = (
    re.compile(r"\bno se ve (un |el )?(sí|no)\b", re.I),
    re.compile(r"\bun sí ni un no\b", re.I),
    re.compile(r"\bni sí ni no\b", re.I),
    re.compile(r"\bla respuesta (es|llega|depende)\b", re.I),
)


def _verdict_language(text, kind, block):
    if kind == "binary" and not block:
        return []
    for pattern in VERDICT_LANGUAGE:
        match = pattern.search(text)
        if match:
            return [
                Issue(
                    "verdict_language",
                    "En una consulta no se responde con sí o no; di lo que se ve sin el marco binario.",
                    match.group(0),
                )
            ]
    return []


CONCORD_FEM = re.compile(
    r"\b(cargar|quedar|estar|seguir|ir|andar|vivir|caminar|sosteniendo|aguantando|cargando)\s+sola\b", re.I
)
CONCORD_FEM_ADJ = re.compile(r"\b(atorada|dispuesta|preparada|abierta|trabada|acelerada)\b", re.I)
CONCORD_MASC_ADJ = re.compile(r"\b(desvelado|dispuesto|preparado|abierto|trabado|acelerado)\b", re.I)
FIGURE_BLEED = re.compile(
    r"\b(una mujer|un hombre)\b[^.!?]{0,60}\b(llega|viene|aparece|se acerca)\b", re.I
)


def _pronoun_unanchored(text, pattern, antecedent_ok):
    if antecedent_ok:
        return False
    for match in pattern.finditer(text):
        before = text[max(0, match.start() - 60) : match.start()].lower()
        if any(w in before for w in ("figura", "moneda", "carta", "imagen")):
            continue
        return True
    return False


def _gender_assumption(text, question, cards=()):
    found = []
    q = question or ""
    if _pronoun_unanchored(text, PRONOUN_FEM, GENDERED_FEM.search(q)):
        found.append(
            Issue(
                "gender_assumption",
                "Usas «ella» sin antecedente en la pregunta; di «tu pareja» o «esa persona».",
                "ella",
            )
        )
    if _pronoun_unanchored(text, PRONOUN_MASC, GENDERED_MASC.search(q)):
        found.append(
            Issue(
                "gender_assumption",
                "Usas «él» sin antecedente en la pregunta; di «tu pareja» o «esa persona».",
                "él",
            )
        )
    if CONCORD_FEM.search(text) and not GENDERED_FEM.search(q):
        found.append(
            Issue(
                "gender_assumption",
                "Concordancia femenina sin antecedente («sola»); escribe sin género.",
                "sola",
            )
        )
    if CONCORD_FEM_ADJ.search(text) and not GENDERED_FEM.search(q):
        found.append(
            Issue(
                "gender_assumption",
                "Concordancia femenina sin antecedente en un adjetivo; escribe sin género.",
                CONCORD_FEM_ADJ.search(text).group(0),
            )
        )
    if CONCORD_MASC_ADJ.search(text) and not GENDERED_MASC.search(q):
        found.append(
            Issue(
                "gender_assumption",
                "Concordancia masculina sin antecedente en un adjetivo; escribe sin género.",
                CONCORD_MASC_ADJ.search(text).group(0),
            )
        )
    if re.search(r"\bel otro\b", text, re.I) and not GENDERED_MASC.search(q):
        found.append(
            Issue(
                "gender_assumption",
                "«El otro» asume género sin antecedente; di «tu pareja» o «esa persona».",
                "el otro",
            )
        )
    if re.search(r"\bla otra\b(?! persona)", text, re.I) and not GENDERED_FEM.search(q):
        found.append(
            Issue(
                "gender_assumption",
                "«La otra» asume género sin antecedente; di «tu pareja» o «esa persona».",
                "la otra",
            )
        )
    has_other = any(c.get("position") == "La otra persona" for c in cards)
    if (
        has_other
        and not GENDERED_FEM.search(q)
        and not GENDERED_MASC.search(q)
    ):
        match = FIGURE_BLEED.search(text)
        if match:
            found.append(
                Issue(
                    "gender_assumption",
                    "La figura del naipe no es la persona: di «esa persona llega…» sin tomar su género.",
                    match.group(0),
                )
            )
    return found


def _gender(text, cards):
    found = []
    lowered = text.lower()
    for card in cards:
        name = card.get("name", "")
        if not name:
            continue
        first = name.split()[0]
        if name.startswith(("El ", "La ", "Los ")):
            article = first.lower()
            core = name[len(first) + 1 :]
        elif first in ("Sota", "Reina", "Junon"):
            article = "la"
            core = name
        else:
            article = "el"
            core = name
        wrong_article = {"el": "la", "la": "el"}.get(article)
        wrong_suffix = {"el": "invertida", "la": "invertido", "los": "invertidas"}[article]
        wrong_direction = "derecha" if article in ("el", "los") else "derecho"
        patterns = []
        if wrong_article:
            patterns.append(f"{wrong_article} {core}")
        if "(" not in name and re.search(rf"\ben {re.escape(core.lower())}\b", lowered):
            patterns.append(f"en {core}")
        patterns.extend([f"{core} {wrong_suffix}", f"{core} {wrong_direction}"])
        match = next((p for p in patterns if p.lower() in lowered), None)
        if match is not None:
            found.append(
                Issue("gender", "Concordancia de artículo o adjetivo de la carta.", match)
            )
    return found


def check(
    bubbles,
    cards=(),
    kind="questions",
    catalog=None,
    block=None,
    question="",
    history=(),
    verdict="",
):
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
    issues.extend(_gender_assumption(text, question, cards))
    issues.extend(_verdict_language(text, kind, block))
    issues.extend(_session_repeat(text, history))
    issues.extend(_visual_claim(text, cards))
    issues.extend(_visual_anchor(text, cards, catalog))
    issues.extend(_verdict_integration(text, kind, verdict))
    issues.extend(_horizon(bubbles, question, kind))

    return issues
