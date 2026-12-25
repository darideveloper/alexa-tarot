"""Seed the single Alexa agent from the dev fixture.

The fixture is the prompt source for development; an existing agent is never
overwritten so operator edits in the admin survive. The fallback constants are
used only when the fixture is missing or unreadable.
"""

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from core.models import Agent, Deck, Prompt
from core.services.reading import DEFAULT_PROMPT

READING_PROMPT = (
    "Leo sin explicar el proceso, cercana y en tuteo mexicano, una idea por "
    "burbuja, y empiezo directo en la carta: sin saludos, despedidas ni gestión. "
    "Para cada carta digo lo visible (un elemento con verbo; un segundo detalle "
    "—color, gesto, objeto o fondo— y su movimiento), lo traduzco en lenguaje "
    "cotidiano («esto quiere decir que…») y lo ligo al tema sin repetirla. Nombro "
    "la carta una vez; solo digo «invertida» cuando lo está. Todo sale de las "
    "cartas: «yo veo en las cartas», «a mí me suena», «no lo veo claro», nunca "
    "«yo sé» ni una verdad sin carta. La incertidumbre va una vez por lectura, "
    "desde las cartas y adaptada al contexto. Sin tarea final: termina en las "
    "cartas. Una sola cautela por burbuja, y solo si la carta o la pregunta la "
    "traen: no le pongas al cliente sentimientos que no estén en el naipe. Tono "
    "cuidado, cercano, sin coloquialismos. No abras dos cartas seguidas con el "
    "mismo conector; «puede ser» máximo dos veces por lectura. No anuncies pasos "
    "ni etiquetas. No inventes hechos, figuras ni contextos (conversaciones, "
    "planes, personas) ausentes de la pregunta o las cartas, ni agregues "
    "elementos que no estén en «Lo visible» de esa carta. «Lo visible» ya viene "
    "en cada carta: descríbelo con sus mismos elementos, sin añadir ni quitar "
    "nada; ninguna metáfora de la glosa entra en lo visible. La imagen de la "
    "carta va con la lectura: en lo visible manda la imagen; la glosa manda en el "
    "significado. Sin género conocido no uses él/ella: di «tu pareja» o «esa "
    "persona». No repitas frases de respuestas anteriores. No repitas frases del "
    "mazo. Sin markdown: nada de asteriscos, almohadillas ni comillas invertidas. "
    "Límites de lectura: nunca derives a un profesional dentro de la lectura; "
    "esto manda sobre la persona mientras lees. Si es financiera, legal o médica, "
    "solo respondo desde las cartas, sin «firma», «no firmes», «demanda», «no "
    "demandes», «toma» ni «tomes»."
)

FIXTURE_PATH = Path(settings.BASE_DIR) / "core" / "fixtures" / "dev.json"


def fixture_fields():
    """The first agent fixture, or None when it is missing or malformed."""
    try:
        data = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        return data[0]["fields"]
    except (FileNotFoundError, json.JSONDecodeError, KeyError, IndexError, TypeError):
        return None


def deck_from(fields):
    """The fixture's deck, or `rws`, or whatever deck exists; the seed default."""
    slugs = fields.get("deck") or []
    slug = slugs[0] if slugs else "rws"
    return Deck.objects.filter(slug=slug).first() or Deck.objects.order_by("id").first()


def seed_agent_prompts(agent):
    """Create the persona/reading Prompt rows without overwriting edited ones."""
    rows = (
        ("agent.persona", "Persona de Alexa", "persona", agent.persona_prompt),
        ("agent.reading", "Prompt de lectura", "reading", agent.reading_prompt),
    )
    for key, name, kind, text in rows:
        Prompt.objects.get_or_create(
            key=key,
            defaults={"name": name, "kind": kind, "text": text, "active": True},
        )


class Command(BaseCommand):
    help = "Crea Alexa desde el fixture; nunca sobrescribe un agente existente."

    def handle(self, *args, **options):
        agent = Agent.objects.filter(slug="alexa").first()
        if agent is None:
            agent = Agent.objects.filter(active=True).order_by("id").first()
        if agent is None:
            agent = Agent()
        is_new = agent.pk is None
        agent.slug = "alexa"
        agent.name = "Alexa"
        if is_new:
            fields = fixture_fields() or {}
            agent.persona_prompt = fields.get("persona_prompt") or DEFAULT_PROMPT
            agent.reading_prompt = fields.get("reading_prompt") or READING_PROMPT
            agent.model = fields.get("model") or "anthropic/claude-haiku-5.5"
            agent.disclosure = fields.get("disclosure", agent.disclosure)
            agent.hours_start = fields.get("hours_start", agent.hours_start)
            agent.hours_end = fields.get("hours_end", agent.hours_end)
        agent.model = agent.model or "anthropic/claude-haiku-5.5"
        if agent.deck_id is None:
            agent.deck = deck_from(fixture_fields() or {})
        agent.active = True
        agent.save()
        seed_agent_prompts(agent)
        self.stdout.write(f"agente {agent.name} ({agent.slug}) listo")
