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
        max_words=240,
        required=(
            "cercana",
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
            "la tendencia es",
        ),
    ),
    "reading.instructions.binary": PromptRule(
        name="Instrucciones · Sí o no",
        kind="instruccion",
        max_words=160,
        required=("70-100", "3-4 burbujas", "firma/no firmes"),
        forbidden=("depende_de_ti",),
    ),
    "reading.instructions.binary_ab": PromptRule(
        name="Instrucciones · Sí o no (A/B forzada)",
        kind="instruccion",
        max_words=160,
        required=("veredicto", "70-100", "3-4 burbujas", "tendencia", "firma/no firmes"),
    ),
    "reading.instructions.questions": PromptRule(
        name="Instrucciones · Preguntas",
        kind="instruccion",
        max_words=100,
        required=("80-120", "2-3", "firma/no firmes"),
    ),
    "reading.instructions.narrative": PromptRule(
        name="Instrucciones · Narrativa",
        kind="instruccion",
        max_words=80,
        required=("350-450", "5-6", "cada posición"),
    ),
    "reading.instructions.time": PromptRule(
        name="Instrucciones · Bloque de tiempo",
        kind="instruccion",
        max_words=90,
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
        required=("destino",),
    ),
    "reading.examples.marsella": PromptRule(
        name="Ejemplos de voz · Marsella",
        kind="instruccion",
        max_words=340,
        required=("Ejemplo bueno", "Ejemplo malo"),
    ),
    "reading.examples.rws": PromptRule(
        name="Ejemplos de voz · RWS",
        kind="instruccion",
        max_words=340,
        required=("Ejemplo bueno", "Ejemplo malo"),
    ),
}


DEFAULTS = {
    "reading.instructions.binary": (
        'Devuelve solo JSON: {"burbujas": ["...", "..."]}. Normalmente 3-4 burbujas y '
        "70-100 palabras, con una guía de unas 25 palabras por burbuja y sin markdown; "
        "si la interpretación da para más o para menos, no fuerces el largo. Abre "
        "nombrando el tema con un elemento visible de la carta en palabras simples. "
        "Di con claridad, integrado en la lectura, hacia dónde se inclina la respuesta: "
        "sí, no por ahora, todavía no, o que las cartas no lo dejan claro; en ese "
        "caso dilo a tu manera desde las cartas («no lo veo claro en las cartas»), "
        "adaptado al contexto, sin usar la fórmula «depende de ti». Nunca dejes la "
        "respuesta implícita ni la encierres en una burbuja seca. Después traduce la "
        "imagen en lenguaje cotidiano y di qué se mueve; cierra con una frase que "
        "salga de las cartas, sin ejercicio ni tarea. Si es financiera, legal o "
        "médica, responde sin decir «firma/no firmes», «demanda/no demandes», "
        "«toma/no tomes»."
    ),
    "reading.instructions.binary_ab": (
        'Devuelve solo JSON: {"veredicto": "si|no_por_ahora|todavia_no|depende_de_ti", '
        '"burbujas": ["...", "..."]}. Normalmente 3-4 burbujas y 70-100 palabras, con una '
        "guía de unas 25 palabras por burbuja y sin markdown; si la interpretación da "
        "para más o para menos, no fuerces el largo. Abre nombrando el tema con un "
        "elemento visible de la carta en palabras simples, y di el veredicto en "
        "palabras integrado con el tema o la imagen en algún lugar de la lectura, sin "
        "dejarlo implícito; nunca el código interno ni una burbuja seca solo con el "
        "veredicto. Después traduce la imagen en lenguaje cotidiano y di qué se mueve; "
        "termina en la tendencia, sin ejercicio ni tarea. Usa exactamente uno de los "
        "cuatro veredictos, y que la frase coincida con el campo. La tendencia sale de "
        "la carta, favorable a lo que el cliente desea. Si es financiera, legal o "
        "médica, da la tendencia sin decir «firma/no firmes», «demanda/no demandes», "
        "«toma/no tomes»."
    ),
    "reading.instructions.questions": (
        'Devuelve solo JSON: {"burbujas": ["...", "..."]}. Normalmente 80-120 palabras '
        "por pregunta en 2-3 burbujas, unas 40 por burbuja y "
        "sin markdown; si la interpretación da para más o para menos, no fuerces el "
        "largo. Abre con una frase simple de lo visible y el tema, sin repetir la "
        "pregunta completa ni numerar. Traduce la imagen en lenguaje cotidiano y "
        "deja que la lectura responda la pregunta desde las cartas; termina ahí, sin "
        "ejercicio ni tarea. No repitas frases de respuestas anteriores. Si es "
        "financiera, legal o médica, responde sin decir "
        "«firma/no firmes», «demanda/no demandes», «toma/no tomes»."
    ),
    "reading.instructions.narrative": (
        'Devuelve solo JSON: {"burbujas": ["...", "..."]}. Normalmente 350-450 palabras '
        "en 5-6 burbujas, unas 75 por burbuja y sin markdown; si una posición da para "
        "más o para menos, no fuerces el largo. Cubre cada posición en orden, una por "
        "burbuja; abre cada una desde un elemento visible en palabras simples y "
        "nombra cada carta una vez. La última muestra hacia dónde sigue la situación "
        "con las condiciones actuales, sin destino ni tarea."
    ),
    "reading.instructions.time": (
        'Devuelve solo JSON: {"burbujas": ["...", "..."]}: tres burbujas, una por '
        "posición y en orden — pasado, presente y futuro. Unas 40-60 palabras por "
        "burbuja, sin markdown. Abre cada burbuja desde un elemento visible y di solo "
        "lo que la carta muestra de ese momento: sin veredictos, sin «tendencias» y "
        "sin consejos; el pasado se explica, no se juzga."
    ),
    "reading.voice.other_person": (
        "La otra persona se describe en tercera persona: lo que la carta muestra "
        "de cómo llega, nunca lo que siente, piensa, esconde o hará."
    ),
    "reading.voice.toward": (
        "La última posición muestra hacia dónde va la situación con las condiciones "
        "actuales; no es un destino. Dilo desde las cartas, con tus palabras, sin "
        "frases hechas."
    ),
    "reading.examples.marsella": (
        "Ejemplo bueno 1 (sí/no): Sobre empezar ese proyecto, en El Sol veo dos niños "
        "jugando dentro de un muro y una cara que mira de frente. Esto quiere decir "
        "que hoy lo principal ya está a la vista y se puede sostener: en las cartas la "
        "respuesta es sí. No está todo resuelto, pero el camino se ve más claro que "
        "ayer.\n\n"
        "Ejemplo bueno 2 (consulta): En lo de tu trabajo, en La Luna veo dos animales "
        "que aúllan frente a una luna con cara y gotas de colores cayendo sobre el "
        "agua. Esto quiere decir que todavía no ves claro qué pesa más: el miedo "
        "agranda las sombras y la decisión queda en pausa. En las cartas no se ve un "
        "sí ni un no; se ve una duda que pide tiempo.\n\n"
        "Ejemplo bueno 3 (amor): En el Seis de Bastos invertido veo bastos con flores y "
        "una figura que levanta algo sin terminar de sentirlo suyo. Esto quiere decir "
        "que hay un logro que por dentro no se siente tuyo. En la Sota de Bastos veo a "
        "alguien joven con un basto en la mano, como si empezara a probar. Su llegada "
        "se siente de prueba, no de apuesta firme; hoy no se ve claro para quién "
        "es el triunfo.\n\n"
        "Ejemplo malo 1: «No es que no haya salida, es que hoy no la ves. La tensión "
        "está en que... La frase que se sostiene sola: la claridad también se "
        "entrena.» Así no: fórmula, etiqueta y aforismo.\n\n"
        "Ejemplo malo 2: «Esta semana siéntate con tu estado de cuenta, haz la lista de "
        "gastos y pídele a tu hermano que firme el acuerdo. No firmes nada sin leerlo.» "
        "Así no: plan de vida y consejo profesional en vez de lectura."
    ),
    "reading.examples.rws": (
        "Ejemplo bueno 1 (sí/no): Sobre empezar ese proyecto, en El Sol veo a un niño "
        "desnudo que monta un caballo blanco y levanta un estandarte rojo, con los "
        "girasoles girados hacia el mismo lado y un sol grande que llena el cielo. Esto "
        "quiere decir que hoy se ve el camino entero: hay claridad y ganas, y en las "
        "cartas la respuesta es sí. No está todo hecho, pero se ve por dónde se "
        "anda.\n\n"
        "Ejemplo bueno 2 (consulta): En lo de tu trabajo, en La Luna veo dos animales que "
        "aúllan bajo una luna con cara y un cangrejo que sale despacio del agua, con dos "
        "torres al fondo y un sendero que se pierde. Esto quiere decir que todavía no ves "
        "claro qué pesa más: el miedo agranda las sombras y la decisión queda en pausa. "
        "En las cartas no se ve un sí ni un no; se ve una duda que pide tiempo.\n\n"
        "Ejemplo bueno 3 (amor): En el Ocho de Copas veo a alguien de espaldas que deja "
        "ocho copas alineadas y camina hacia las montañas con un bastón, bajo una luna. "
        "Esto quiere decir que ya no busca más de lo mismo: el vaso está lleno y no "
        "sacia. En la Reina de Copas veo a una mujer que sostiene una copa cerrada frente "
        "al mar y la mira con calma. Su llegada es tranquila y contenida, más de "
        "sostener que de derramar. Hoy se ve a alguien que se cuida antes de "
        "entregarse.\n\n"
        "Ejemplo malo 1: «No es que no haya salida, es que hoy no la ves. La tensión "
        "está en que... La frase que se sostiene sola: la claridad también se "
        "entrena.» Así no: fórmula, etiqueta y aforismo.\n\n"
        "Ejemplo malo 2: «Esta semana siéntate con tu estado de cuenta, haz la lista de "
        "gastos y pídele a tu hermano que firme el acuerdo.» Así no: plan de vida y "
        "consejo profesional en vez de lectura."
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
