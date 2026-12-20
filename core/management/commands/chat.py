"""Terminal driver for the active spreads: menu, then one question per line.

Real by default; `--fake` swaps the model call so tests never touch the
network. Each flow runs in memory and nothing is stored (docs/records/spec.md).
"""

import json
import sys

from django.core.management.base import BaseCommand, CommandError

from core.models import Agent, Spread
from core.services import deck, llm, reading


def _fake(cards):
    ids = " ".join(card["id"] for card in cards)

    def complete(messages):
        return json.dumps({"burbujas": [f"Cartas: {len(cards)} | {ids}"]})

    return complete


class Command(BaseCommand):
    help = "Answer tarot questions from stdin; real OpenRouter unless --fake."

    def add_arguments(self, parser):
        parser.add_argument("--fake", action="store_true", help="Use a fake model reply.")
        parser.add_argument("--agent", default="", help="Slug del agente; por defecto el primero activo.")
        parser.add_argument("--deck", default="", help="Baraja; por defecto la del agente.")
        parser.add_argument("--name", default="", help="Nombre del cliente.")
        parser.add_argument("--product", default="", help="Producto comprado.")
        parser.add_argument("--situation", default="", help="Situación del cliente.")
        parser.add_argument("--summary", default="", help="Resumen de la conversación.")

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
        if options["agent"]:
            agent = Agent.objects.filter(slug=options["agent"]).first()
            if agent is None:
                raise CommandError(f"no existe el agente: {options['agent']}")
        else:
            agent = Agent.objects.filter(active=True).order_by("id").first()
        deck_slug = options["deck"] or (agent.deck.slug if agent else "marsella")
        try:
            deck_slug = deck.resolve(deck_slug).slug
        except deck.DeckError as exc:
            raise CommandError(str(exc))
        prompt = reading.system_prompt(agent)
        catalog = deck.load(deck_slug)
        client = {
            key: value.strip()
            for key, value in (
                ("name", options["name"]),
                ("product", options["product"]),
                ("situation", options["situation"]),
                ("summary", options["summary"]),
            )
            if value.strip()
        } or None

        history = []
        used = set()
        slots = set(spread.positions.values_list("question_index", flat=True))
        draws = []
        if spread.kind != Spread.Kind.NARRATIVE and 0 in slots:
            draws.append((reading.TIME_QUESTION, 0))
        questions = spread.question_count()
        if questions:
            draws.extend((None, index) for index in range(1, questions + 1))
        else:
            draws.append((spread.name, None))
        for fixed_question, question_index in draws:
            if fixed_question is None:
                question = sys.stdin.readline().strip()
                if not question:
                    return
            else:
                question = fixed_question
            cards = deck.draw_spread(spread, deck_slug, question_index, exclude=used)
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
                    catalog=catalog,
                    client=client,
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
            if result.synthesis:
                self.stdout.write(result.synthesis)
                self.stdout.write("")
            history.append({"question": question, "bubbles": result.bubbles})
