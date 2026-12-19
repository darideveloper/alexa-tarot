"""Print a deck in the terminal: one card or the whole list of one deck."""

from django.core.management.base import BaseCommand, CommandError

from core.services import deck


class Command(BaseCommand):
    help = "Muestra una carta o la lista de las 78 de una baraja."

    def add_arguments(self, parser):
        parser.add_argument(
            "--deck",
            default="marsella",
            help="Baraja a mostrar (por defecto, marsella).",
        )
        parser.add_argument(
            "--card",
            metavar="ID",
            help="Id de la carta, por ejemplo mayor-00-loco.",
        )

    def handle(self, *args, **options):
        try:
            deck_slug = deck.resolve(options["deck"]).slug
        except deck.DeckError as exc:
            raise CommandError(str(exc))

        if options["card"]:
            try:
                card = deck.card(deck_slug, options["card"])
            except deck.DeckError as exc:
                raise CommandError(str(exc))
            self._print_card(options["card"], card)
            return
        try:
            data = deck.load(deck_slug)
        except deck.DeckError as exc:
            raise CommandError(str(exc))
        for card_id, card in data.items():
            self.stdout.write(f"{card_id}  {card['name']}")
        self.stdout.write(f"{len(data)} cartas · {deck_slug}")

    def _print_card(self, card_id, card):
        label = f"{card['name']} ({card_id})"
        if card["arcana"] == "mayor":
            label += f" · mayor {card['number']}"
        else:
            label += f" · {card['suit']} {card['rank']}"
        self.stdout.write(label)
        self.stdout.write("")
        self.stdout.write("A favor")
        self.stdout.write("  palabras: " + ", ".join(card["keywords"]))
        self.stdout.write("  tendencia: " + deck.LEAN_LABELS[card["lean"]])
        self.stdout.write("  " + card["meaning"])
        self.stdout.write("")
        self.stdout.write("Invertida")
        self.stdout.write("  palabras: " + ", ".join(card["reversed_keywords"]))
        self.stdout.write("  tendencia: " + deck.LEAN_LABELS[card["reversed_lean"]])
        self.stdout.write("  " + card["reversed_meaning"])
        self.stdout.write("")
        self.stdout.write("La otra persona")
        self.stdout.write("  a favor: " + card["other_meaning"])
        self.stdout.write("  invertida: " + card["other_reversed_meaning"])
