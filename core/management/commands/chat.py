"""Terminal driver for the reading core: menu, then one question per line.

Real by default; `--fake` swaps the model call so tests never touch the
network. Nothing is stored (docs/records/spec.md).
"""

import sys

from django.core.management.base import BaseCommand

from core.services import deck, reading

PROMPT = (
    "Eres una tarotista mexicana. Lees las cartas y respondes en español, "
    "sin markdown, sin mencionar que eres una IA."
)

MENU = {
    "1": ("questions", "muestra"),
    "2": ("binary", "sino"),
    "3": ("narrative", "amor"),
}


def _fake(messages):
    return '{"veredicto": "si", "burbujas": ["Una respuesta.", "Otra respuesta."]}'


class Command(BaseCommand):
    help = "Answer tarot questions from stdin; real OpenRouter unless --fake."

    def add_arguments(self, parser):
        parser.add_argument("--fake", action="store_true", help="Use a fake model reply.")

    def handle(self, *args, **options):
        complete = _fake if options["fake"] else None

        self.stdout.write("1) consulta  2) sí o no  3) narrativa")
        choice = sys.stdin.readline().strip()
        if choice not in MENU:
            return
        kind, shape = MENU[choice]

        while True:
            question = sys.stdin.readline().strip()
            if not question:
                return
            result = reading.read(
                question, deck.draw(shape), kind, prompt=PROMPT, complete=complete
            )
            for bubble in result.bubbles:
                self.stdout.write(bubble)
                self.stdout.write("")
