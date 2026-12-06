"""Draw a spread in the terminal and print every card with its position."""

import random

from django.core.management.base import BaseCommand, CommandError

from core.services import deck


class Command(BaseCommand):
    help = "Tira una de las cinco tiradas y muestra cada carta con su posición."

    def add_arguments(self, parser):
        parser.add_argument(
            "--shape",
            default="muestra",
            choices=sorted(deck.SHAPES),
            help="Tirada a mostrar (por defecto muestra).",
        )
        parser.add_argument(
            "--seed",
            type=int,
            help="Semilla para repetir exactamente la misma tirada.",
        )

    def handle(self, *args, **options):
        seed = options["seed"]
        rng = random.Random(seed) if seed is not None else None
        try:
            drawn = deck.draw(options["shape"], rng)
        except deck.DeckError as exc:
            raise CommandError(str(exc))
        header = options["shape"]
        if seed is not None:
            header += f" · semilla {seed}"
        self.stdout.write(header)
        cards = deck.load()
        for index, card in enumerate(drawn, start=1):
            orientation = "invertida" if card["reversed"] else "al derecho"
            lean = cards[card["id"]]["reversed_lean" if card["reversed"] else "lean"]
            self.stdout.write(
                f"{index}. {card['position']} — {card['name']} "
                f"({orientation}, tendencia: {deck.LEAN_LABELS[lean]})"
            )
