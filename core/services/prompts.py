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
            "cercana",
            "práctica reflexiva",
            "sin markdown",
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
        required=("veredicto", "70-100", "3-4 burbujas", "práctica", "firma/no firmes"),
    ),
    "reading.instructions.questions": PromptRule(
        name="Instrucciones · Preguntas",
        kind="instruccion",
        max_words=85,
        required=("80-120", "2-3", "práctica", "firma/no firmes"),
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
        '"burbujas": ["...", "..."]}. Responde en 3-4 burbujas, 70-100 palabras, máximo '
        "25 por burbuja, sin markdown. Abre nombrando el tema y di el veredicto integrado "
        "en la primera burbuja, junto a la imagen de la carta; nunca solo en una burbuja "
        "propia ni lo dejes para el final. Después, qué se mueve en la situación, y "
        "termina con una práctica reflexiva breve e interna. Usa exactamente uno de los "
        "cuatro veredictos, y que la frase coincida con el campo. La tendencia sale de la "
        "carta, favorable a lo que el cliente desea. Si es financiera, legal o médica, da "
        "la tendencia sin decir «firma/no firmes», «demanda/no demandes», «toma/no tomes»."
    ),
    "reading.instructions.questions": (
        'Devuelve solo JSON: {"burbujas": ["...", "..."]}. 80-120 palabras por pregunta, en '
        "2-3 burbujas, sin markdown. Máximo 40 palabras por burbuja. Abre nombrando el "
        "tema en una frase natural, sin repetir la pregunta completa ni numerar. "
        "Interpreta la carta y termina con una práctica reflexiva breve, interna y "
        "simbólica, no con un plan de cuentas, trámites o decisiones. Si es financiera, "
        "legal o médica, da la tendencia sin decir «firma/no firmes», «demanda/no "
        "demandes», «toma/no tomes». Cumple el rango: ni más ni menos."
    ),
    "reading.instructions.narrative": (
        'Devuelve solo JSON: {"burbujas": ["...", "..."]}. 350-450 palabras, en 5-6 '
        "burbujas, sin markdown. Máximo 75 palabras por burbuja. Cubre cada posición en "
        "orden, una burbuja por posición; nombra cada carta una vez. Termina con una "
        "práctica reflexiva breve, interna y simbólica."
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
        "Ejemplo bueno 1 (sí/no): Sobre empezar ese proyecto, El Sol viene con luz y la "
        "respuesta se inclina a sí, porque ya hay algo visible que sostener. Quédate un "
        "rato con esa imagen y escribe qué parte de ti ya empezó antes de que te dieras "
        "cuenta.\n\n"
        "Ejemplo bueno 2 (consulta): En lo de tu trabajo, La Luna deja una imagen de "
        "niebla: a mí me suena a que todavía no ves claro qué pesa más. Cuando puedas, "
        "escribe qué emoción aparece si piensas en quedarte y cuál aparece si piensas en "
        "irte, sin decidir todavía.\n\n"
        "Ejemplo bueno 3 (amor): En el Seis de Bastos invertido veo un logro que todavía "
        "no sientes tuyo, como algo ganado hacia afuera. Pregúntate para quién estás "
        "ganando. Esta noche, escribe qué quieres sentir en la relación y qué ya no "
        "quieres seguir cargando, en silencio y sin enviarlo.\n\n"
        "Ejemplo malo 1: «No es que no haya salida, es que hoy no la ves. La tensión "
        "está en que... La frase que se sostiene sola: la claridad también se "
        "entrena.» Así no: fórmula, etiqueta y aforismo.\n\n"
        "Ejemplo malo 2: «Esta semana siéntate con tu estado de cuenta, haz la lista de "
        "gastos y pídele a tu hermano que firme el acuerdo. No firmes nada sin leerlo.» "
        "Así no: plan de vida y consejo profesional en vez de lectura."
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
