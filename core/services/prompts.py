"""Prompt catalog: keys, defaults, word limits and validation.

The prompts live in the database and are edited in the admin. This module is
the single place for the key list and the rules the admin must enforce.
"""

from typing import NamedTuple

from django.core.exceptions import ValidationError


class PromptRule(NamedTuple):
    name: str
    kind: str
    max_words: int
    required: tuple[str, ...] = ()
    forbidden: tuple[str, ...] = ()


PROMPT_RULES = {
    "agent.persona": PromptRule(
        name="Persona de Alexa",
        kind="persona",
        max_words=300,
        required=(
            "Identidad",
            "Tono",
            "Reglas duras",
            "Límites",
            "Divulgación",
            "Formato",
            "«Mucho gusto»",
            "«Va»",
            "«Ya me aparece tu pago»",
            "«¿Te mando el link?»",
            "nunca «Perfecto»",
            "sin precio premium",
            "Financiero",
            "no infiero el género",
            "avisar a alguien",
            "No invento hechos",
        ),
        forbidden=("Vendedora:", "Lectora:"),
    ),
    "agent.reading": PromptRule(
        name="Prompt de lectura",
        kind="reading",
        max_words=200,
        required=(
            "Imagen",
            "Tensión",
            "Reencuadre",
            "Acción",
            "yo veo en las cartas",
            "a mí me suena",
            "no lo veo claro",
            "nunca «yo sé»",
            "Un solo nombre de carta",
            "máximo un",
            "No inventes hechos",
            "No copies más de cinco palabras",
            "no anuncies",
            "Límites",
        ),
        forbidden=(
            "conecta con tu pregunta",
            "la carta muestra",
            "con una condición",
            "ese es el paso que pide",
            "cierra",
            "lo que tiene que ver",
            "ahora lo que",
            "vamos con",
        ),
    ),
    "reading.instructions.binary": PromptRule(
        name="Instrucciones · Sí o no",
        kind="instruccion",
        max_words=140,
        required=("veredicto", "condición", "acción", "40-70"),
    ),
    "reading.instructions.questions": PromptRule(
        name="Instrucciones · Preguntas",
        kind="instruccion",
        max_words=60,
        required=("80-120", "2-3"),
    ),
    "reading.instructions.narrative": PromptRule(
        name="Instrucciones · Narrativa",
        kind="instruccion",
        max_words=40,
        required=("350-450", "5-6"),
    ),
    "reading.instructions.time": PromptRule(
        name="Instrucciones · Bloque de tiempo",
        kind="instruccion",
        max_words=40,
        required=("pasado", "presente", "futuro"),
    ),
    "reading.voice.other_person": PromptRule(
        name="Voz · La otra persona",
        kind="voz",
        max_words=60,
        required=("tercera persona", "nunca"),
    ),
    "reading.voice.toward": PromptRule(
        name="Voz · Hacia dónde va",
        kind="voz",
        max_words=40,
        required=("condicional", "si nada cambia"),
    ),
}


DEFAULTS = {
    "reading.instructions.binary": (
        'Devuelve solo JSON: {"veredicto": "si|no_por_ahora|todavia_no|depende_de_ti", '
        '"burbujas": ["...", "..."]}. Responde en cuatro partes, una por burbuja: '
        "veredicto, carta y porqué, condición y acción. 2-4 burbujas. El veredicto "
        "parte de la tendencia de la carta (reversed_lean si está invertida). La "
        "tendencia es favorable a lo que el cliente desea; si la pregunta está en "
        "negativo, invierte la redacción, no la tendencia. 40-70 palabras, sin "
        "markdown."
    ),
    "reading.instructions.questions": (
        'Devuelve solo JSON: {"burbujas": ["...", "..."]}. 80-120 palabras por '
        "pregunta, en 2-3 burbujas, sin markdown."
    ),
    "reading.instructions.narrative": (
        'Devuelve solo JSON: {"burbujas": ["...", "..."]}. 350-450 palabras, en '
        "5-6 burbujas, sin markdown."
    ),
    "reading.instructions.time": (
        "Explica qué dicen las cartas sobre el pasado, el presente y el futuro, "
        "una explicación por posición."
    ),
    "reading.voice.other_person": (
        "La otra persona se describe en tercera persona: lo que la carta muestra "
        "de cómo llega, nunca lo que siente, piensa, esconde o hará."
    ),
    "reading.voice.toward": (
        "Hacia dónde va se enuncia en condicional («si nada cambia»), nunca como "
        "sentencia."
    ),
}


def rule_for(key):
    return PROMPT_RULES.get(key)


def validate_prompt(key, text):
    """Raise ValidationError when the text breaks the rules for its key."""
    rule = rule_for(key)
    if rule is None:
        raise ValidationError({"key": f"Clave desconocida: {key}."})
    body = (text or "").strip()
    if not body:
        raise ValidationError({"text": "El prompt no puede estar vacío."})
    words = len(body.split())
    if words > rule.max_words:
        raise ValidationError(
            {"text": f"Máximo {rule.max_words} palabras; tiene {words}."}
        )
    lowered = body.lower()
    for term in rule.required:
        if term.lower() not in lowered:
            raise ValidationError({"text": f"Falta la sección o frase: «{term}»."})
    for term in rule.forbidden:
        if term.lower() in lowered:
            raise ValidationError({"text": f"No puede contener: «{term}»."})


def prompt_text(key, agent=None):
    """The active DB prompt, the agent field, or the static default."""
    from core.models import Prompt

    row = Prompt.objects.filter(key=key, active=True).first()
    if row is not None:
        return row.text
    if agent is not None:
        if key == "agent.persona":
            return agent.persona_prompt
        if key == "agent.reading":
            return agent.reading_prompt
    return DEFAULTS.get(key, "")
