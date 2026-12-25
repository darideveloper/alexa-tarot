"""Run the reading eval fixture and report what the output guard finds."""

import json
from collections import Counter
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core.models import Agent
from core.services import deck, llm, reading, reading_guard

DEFAULT_FIXTURE = "core/fixtures/reading_eval.{deck}.json"


class Command(BaseCommand):
    help = "Corre el fixture de lecturas y reporta los issues del guard."

    def add_arguments(self, parser):
        parser.add_argument(
            "--fake",
            action="store_true",
            help="Usa las respuestas del fixture; no llama a OpenRouter.",
        )
        parser.add_argument(
            "--deck",
            default="",
            help="Baraja del catálogo; por defecto, la del agente.",
        )
        parser.add_argument(
            "--fixture",
            default="",
            help="Ruta del fixture JSON; por defecto, el de la baraja.",
        )
        parser.add_argument(
            "--show",
            action="store_true",
            help="Imprime las burbujas de cada lectura.",
        )

    def handle(self, *args, **options):
        agent = Agent.objects.filter(active=True).order_by("id").first()
        deck_slug = options["deck"] or (agent.deck.slug if agent else "marsella")
        try:
            deck_slug = deck.resolve(deck_slug).slug
        except deck.DeckError as exc:
            raise CommandError(str(exc))

        name = options["fixture"] or DEFAULT_FIXTURE.format(deck=deck_slug)
        path = Path(name)
        if not path.is_absolute():
            path = Path(settings.BASE_DIR) / path
        if not path.exists():
            raise CommandError(f"No existe el fixture: {path}")

        cases = json.loads(path.read_text(encoding="utf-8"))
        prompt = reading.system_prompt(agent) if agent else reading.DEFAULT_PROMPT
        catalog = deck.load(deck_slug)

        total = 0
        issue_total = 0
        by_code = Counter()

        for case in cases:
            history = []
            for index, step in enumerate(case["steps"], start=1):
                question = reading.TIME_QUESTION if step.get("time") else step["question"]
                kind = step.get("kind", "questions")
                cards = step["cards"]
                reply = step.get("reply", {"burbujas": []})
                complete = (
                    lambda messages, reply=reply: json.dumps(reply, ensure_ascii=False)
                ) if options["fake"] else None
                try:
                    result = reading.read(
                        question,
                        cards,
                        kind,
                        prompt=prompt,
                        history=history,
                        complete=complete,
                        model=agent.model if agent else None,
                        catalog=catalog,
                        client=case.get("client"),
                    )
                except llm.LlmError as exc:
                    self.stdout.write(f"{case['name']} · {index} · error: {exc}")
                    continue

                issues = reading_guard.check(
                    result.bubbles,
                    cards,
                    kind,
                    catalog,
                    block="time" if step.get("time") else None,
                    question=question,
                    history=[b for item in history for b in item["bubbles"]],
                    verdict=result.verdict,
                )
                total += 1
                issue_total += len(issues)
                for issue in issues:
                    by_code[issue.code] += 1
                codes = ", ".join(sorted({issue.code for issue in issues})) or "ok"
                words = sum(len(bubble.split()) for bubble in result.bubbles)
                self.stdout.write(
                    f"{case['name']} · {index} · {len(result.bubbles)} burbujas · "
                    f"{words} palabras · {codes}"
                )
                if options["show"]:
                    for bubble in result.bubbles:
                        self.stdout.write(f"  · {bubble}")
                history.append({"question": question, "bubbles": result.bubbles})

        self.stdout.write("")
        self.stdout.write(f"lecturas: {total} · issues: {issue_total}")
        self.stdout.write(
            "por código: "
            + (
                ", ".join(f"{code}={count}" for code, count in sorted(by_code.items()))
                or "ninguno"
            )
        )
