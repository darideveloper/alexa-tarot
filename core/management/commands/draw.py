"""Draw a spread in the terminal and print every card with its position."""

import random

from django.core.management.base import BaseCommand, CommandError

from core.services import deck


class Command(BaseCommand):
    help = "Tira una de las cinco tiradas y muestra cada carta con su posición."

    def add_arguments(self, parser):
        parser.add_argument(
            "--deck",
            default="marsella",
            help="Baraja a tirar (por defecto, marsella).",
        )
        parser.add_argument(
            "--shape",
            default="una-pregunta",
            help="Tirada activa a mostrar, por su identificador (por defecto una-pregunta).",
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
            deck_slug = deck.resolve(options["deck"]).slug
            drawn = deck.draw(options["shape"], deck_slug, rng)
        except deck.DeckError as exc:
            raise CommandError(str(exc))
        header = f"{options['shape']} · {deck_slug}"
        if seed is not None:
            header += f" · semilla {seed}"
        self.stdout.write(header)
        cards = deck.load(deck_slug)
        for index, card in enumerate(drawn, start=1):
            orientation = "invertida" if card["reversed"] else "al derecho"
            lean = cards[card["id"]]["reversed_lean" if card["reversed"] else "lean"]
            self.stdout.write(
                f"{index}. {card['position']} — {card['name']} "
                f"({orientation}, tendencia: {deck.LEAN_LABELS[lean]})"
            )
