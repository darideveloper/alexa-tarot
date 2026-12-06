"""Terminal driver for the active spreads: menu, then one question per line.

Real by default; `--fake` swaps the model call so tests never touch the
network. Each flow runs in memory and nothing is stored (docs/records/spec.md).
"""

import json
import sys

from django.core.management.base import BaseCommand

from core.models import Agent, Spread
from core.services import deck, llm, reading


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
        spreads = list(Spread.objects.filter(active=True))
        self.stdout.write(
            "  ".join(
                f"{index}) {spread.name}"
                for index, spread in enumerate(spreads, start=1)
            )
        )
        choice = sys.stdin.readline().strip()
        if not choice.isdigit() or not 1 <= int(choice) <= len(spreads):
            return
        spread = spreads[int(choice) - 1]
        agent = Agent.objects.filter(active=True).order_by("id").first()
        prompt = reading.system_prompt(agent)

        history = []
        used = set()
        questions = spread.question_count()
        for question_index in range(1, questions + 1) if questions else (None,):
            if question_index is None:
                question = spread.name
            else:
                question = sys.stdin.readline().strip()
                if not question:
                    return
            cards = deck.draw_spread(spread, question_index, exclude=used)
            used.update(card["id"] for card in cards)
            complete = _fake(cards) if options["fake"] else None
            try:
                result = reading.read(
                    question,
                    cards,
                    spread.kind,
                    prompt=prompt,
                    history=history,
                    complete=complete,
                    model=agent.model if agent else None,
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
