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
        max_words=220,
        required=(
            "cercana",
            "verbo, objeto y momento",
            "yo veo en las cartas",
            "a mí me suena",
            "no lo veo claro",
            "nunca «yo sé»",
            "nombro la carta una vez",
            "No inventes hechos",
            "No repitas frases del mazo",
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
            "Imagen:",
            "Tensión:",
            "Reencuadre:",
            "Acción:",
            "frase que se sostenga sola",
            "máximo un",
            "si nada cambia",
            "no es X, es Y",
        ),
    ),
    "reading.instructions.binary": PromptRule(
        name="Instrucciones · Sí o no",
        kind="instruccion",
        max_words=140,
        required=("veredicto", "70-100", "3-4 burbujas", "acción", "firma/no firmes"),
    ),
    "reading.instructions.questions": PromptRule(
        name="Instrucciones · Preguntas",
        kind="instruccion",
        max_words=60,
        required=("80-120", "2-3", "acción", "firma/no firmes"),
    ),
    "reading.instructions.narrative": PromptRule(
        name="Instrucciones · Narrativa",
        kind="instruccion",
        max_words=45,
        required=("350-450", "5-6", "cada posición"),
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
        required=("tendencia", "destino"),
    ),
    "reading.examples": PromptRule(
        name="Ejemplos de voz",
        kind="instruccion",
        max_words=300,
        required=("Ejemplo bueno", "Ejemplo malo"),
    ),
}


DEFAULTS = {
    "reading.instructions.binary": (
        'Devuelve solo JSON: {"veredicto": "si|no_por_ahora|todavia_no|depende_de_ti", '
        '"burbujas": ["...", "..."]}. Responde en 3-4 burbujas: veredicto, carta y '
        "porqué, qué condición lo cambia y una acción concreta. 70-100 palabras, sin "
        "markdown. Máximo 25 palabras por burbuja. Usa exactamente uno de los cuatro "
        "veredictos; no inventes "
        "variantes. El veredicto parte de la tendencia de la carta (reversed_lean si "
        "está invertida); la tendencia es favorable a lo que el cliente desea. Si la "
        "pregunta está en negativo, invierte la redacción, no la tendencia. Si pide "
        "una decisión financiera, legal o médica, da la tendencia como lectura, sin "
        "decir «firma/no firmes», «demanda/no demandes», «toma/no tomes»; la acción "
        "es revisar, preguntar o consultar a un profesional. La acción tiene verbo, "
        "objeto y momento."
    ),
    "reading.instructions.questions": (
        'Devuelve solo JSON: {"burbujas": ["...", "..."]}. 80-120 palabras por '
        "pregunta, en 2-3 burbujas, sin markdown. Máximo 40 palabras por burbuja. "
        "Cubre la carta, la pregunta y una "
        "acción concreta; termina en la acción. Si es financiera, legal o médica, da "
        "la tendencia sin decir «firma/no firmes», «demanda/no demandes», «toma/no "
        "tomes». Cumple el rango: ni más ni menos."
    ),
    "reading.instructions.narrative": (
        'Devuelve solo JSON: {"burbujas": ["...", "..."]}. 350-450 palabras, en '
        "5-6 burbujas, sin markdown. Máximo 75 palabras por burbuja. Cubre cada "
        "posición en orden, una burbuja por posición; nombra cada carta una vez. "
        "Termina en la acción. Cumple el rango: desarrolla cada posición."
    ),
    "reading.instructions.time": (
        "Explica qué dicen las cartas sobre el pasado, el presente y el futuro, "
        "una posición por burbuja y en orden."
    ),
    "reading.voice.other_person": (
        "La otra persona se describe en tercera persona: lo que la carta muestra "
        "de cómo llega, nunca lo que siente, piensa, esconde o hará."
    ),
    "reading.voice.toward": (
        "La última posición describe la tendencia que sigue la situación con las "
        "condiciones actuales; no es un destino. Dilo con tus palabras, sin frases "
        "hechas."
    ),
    "reading.examples": (
        "Ejemplo bueno 1 (sí/no): Sí. Veo en El Sol que ya tienes lo necesario para "
        "empezar. Esta semana, aparta una hora y escribe el primer correo. No esperes "
        "a tener el plan completo.\n\n"
        "Ejemplo bueno 2 (consulta): Veo en La Luna que te falta un número claro: "
        "cuánto entra y cuánto sale. Hoy mismo, siéntate con tu estado de cuenta y "
        "escríbelo. Con ese número, decide el siguiente paso.\n\n"
        "Ejemplo bueno 3 (amor): En el Seis de Bastos invertido veo un logro que no "
        "sientes tuyo. Pregúntate para quién estás ganando. Esta semana, escribe tres "
        "cosas que quieres de la relación y tres que no estás dispuesta a seguir "
        "dando. Con esa lista, habla con él.\n\n"
        "Ejemplo malo 1: «No es que no haya salida, es que hoy no la ves. La tensión "
        "está en que... La frase que se sostiene sola: la claridad también se "
        "entrena.» Así no: fórmula, etiqueta y aforismo.\n\n"
        "Ejemplo malo 2: «Lo que sí puedes hacer ya: esperar a tener el saldo real "
        "visto y una sola razón clara. No firmes nada.» Así no: acción comprimida y "
        "consejo financiero."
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
