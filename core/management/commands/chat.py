"""Terminal driver for the five services: menu, then one question per line.

Real by default; `--fake` swaps the model call so tests never touch the
network. Each flow runs in memory and nothing is stored (docs/records/spec.md).
"""

import json
import sys

from django.core.management.base import BaseCommand

from core.services import catalog, deck, llm, reading

PROMPT = (
    "Eres una tarotista mexicana. Lees las cartas y respondes en español, "
    "sin markdown, sin mencionar que eres una IA."
)


def _fake(cards):
    ids = " ".join(card["id"] for card in cards)

    def complete(messages):
        return json.dumps(
            {"veredicto": "si", "burbujas": [f"Cartas: {len(cards)} | {ids}"]}
        )

    return complete


class Command(BaseCommand):
    help = "Answer tarot questions from stdin; real OpenRouter unless --fake."

    def add_arguments(self, parser):
        parser.add_argument("--fake", action="store_true", help="Use a fake model reply.")

    def handle(self, *args, **options):
        services = list(catalog.SERVICES.values())
        self.stdout.write(
            "  ".join(
                f"{index}) {service.name}"
                for index, service in enumerate(services, start=1)
            )
        )
        choice = sys.stdin.readline().strip()
        if not choice.isdigit() or not 1 <= int(choice) <= len(services):
            return
        service = services[int(choice) - 1]

        history = []
        used = set()
        for positions in service.draws:
            if service.questions:
                question = sys.stdin.readline().strip()
                if not question:
                    return
            else:
                question = service.name
            cards = deck.draw(positions, exclude=used)
            used.update(card["id"] for card in cards)
            complete = _fake(cards) if options["fake"] else None
            try:
                result = reading.read(
                    question,
                    cards,
                    service.kind,
                    prompt=PROMPT,
                    history=history,
                    complete=complete,
                )
            except llm.LlmError:
                self.stdout.write(
                    "El modelo no respondió; intenta de nuevo en un momento."
                )
                self.stdout.write("")
                continue
            for bubble in result.bubbles:
                self.stdout.write(bubble)
                self.stdout.write("")
            history.append({"question": question, "bubbles": result.bubbles})
