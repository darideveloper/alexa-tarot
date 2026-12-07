"""Seed the single Alexa agent: name, slug and both prompts."""

from django.core.management.base import BaseCommand

from core.models import Agent
from core.services.reading import DEFAULT_PROMPT

READING_PROMPT = (
    "Habla en segunda persona, sin apelativos ni emojis. El consejo sale de la "
    "carta y nunca contradice su inclinación; no inventes símbolos. Responde en "
    "español y no menciones que eres una IA."
)


class Command(BaseCommand):
    help = "Crea o actualiza el agente Alexa con la persona y el tono base."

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
            agent.persona_prompt = DEFAULT_PROMPT
            agent.reading_prompt = READING_PROMPT
        agent.model = agent.model or "deepseek/deepseek-v4.1-flash"
        agent.active = True
        agent.save()
        self.stdout.write(f"agente {agent.name} ({agent.slug}) listo")
