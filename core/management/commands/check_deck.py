"""Validate the decks, the cards, the spreads and the products; read-only.

Counts are per deck: deactivating a card is supported, so 78 per deck is the
invariant and fewer than 78 active is a warning. Usable from CI and `start.sh`.
"""

from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from core.constants import TOTAL_CARDS
from core.models import Deck, DeckCard, Product, Spread

# Marsella only: its three Lequart scans carry a label that differs from the standard name.
MAJOR_LABELS = {
    "mayor-02-papisa": "JUNON",
    "mayor-05-papa": "JVPITER",
    "mayor-16-torre": "LA MAISON DIEU",
}

STANDARD_LABELS = {
    "mayor-02-papisa": "LA PAPESSE",
    "mayor-05-papa": "LE PAPE",
    "mayor-16-torre": "LA TOUR",
}


def _messages(exc):
    return "; ".join(exc.messages)


class Command(BaseCommand):
    help = "Revisa barajas, cartas, tiradas y productos sin escribir nada."

    def add_arguments(self, parser):
        parser.add_argument(
            "--deck",
            help="Baraja a revisar; por defecto, todas las que existan.",
        )
        parser.add_argument(
            "--audit",
            action="store_true",
            help="Lista las cartas, sus imágenes y los rótulos de la baraja.",
        )

    def _audit(self, deck, cards):
        image_dir = Path(settings.BASE_DIR) / "static" / "cards" / deck.slug
        is_marsella = deck.slug == "marsella"
        missing = []
        variants = []
        for card in cards:
            image = image_dir / f"{card.slug}.webp"
            exists = image.is_file() and image.stat().st_size > 0
            if not exists:
                missing.append(card.slug)
            if is_marsella:
                label = MAJOR_LABELS.get(card.slug, "")
                standard = STANDARD_LABELS.get(card.slug)
                if standard and label != standard:
                    variants.append((card.slug, card.name, label, standard))
                shown = label or "sin rótulo" if card.arcana == "mayor" else "palo"
            else:
                shown = (
                    "arcano mayor"
                    if card.arcana == "mayor"
                    else f"{card.suit} {card.rank}"
                )
            self.stdout.write(
                f"{deck.slug} · {card.slug} · {card.name} · {shown} · "
                f"{'imagen OK' if exists else 'FALTA imagen'}"
            )
        for slug, name, label, standard in variants:
            self.stdout.write(
                f"variante asumida: {slug} · {name} · imagen «{label}» · "
                f"estándar «{standard}»"
            )
        self.stdout.write(
            f"auditoría {deck.slug}: {cards.count()} cartas · {len(missing)} sin "
            f"imagen · {len(variants)} variantes"
        )
        if missing:
            raise CommandError(
                f"{len(missing)} carta(s) sin imagen en {deck.slug}: "
                f"{', '.join(missing)}"
            )

    def handle(self, *args, **options):
        errors = []
        warnings = []
        if options["deck"]:
            decks = list(Deck.objects.filter(slug=options["deck"]))
            if not decks:
                raise CommandError(f"no existe la baraja: {options['deck']}")
        else:
            decks = list(Deck.objects.all())
        if not decks:
            errors.append("no hay barajas")

        for deck in decks:
            cards = DeckCard.objects.filter(deck=deck)
            total = cards.count()
            active = cards.filter(active=True).count()
            if total != TOTAL_CARDS:
                errors.append(
                    f"la baraja {deck.slug} tiene {total} cartas, "
                    f"se esperaban {TOTAL_CARDS}"
                )
            if total and not active:
                errors.append(f"la baraja {deck.slug} no tiene cartas activas")
            elif active < TOTAL_CARDS:
                warnings.append(
                    f"la baraja {deck.slug} tiene {active} cartas activas: una "
                    "tirada larga puede quedarse sin cartas"
                )
            for card in cards:
                try:
                    card.full_clean()
                except ValidationError as exc:
                    errors.append(f"carta {deck.slug}/{card.slug}: {_messages(exc)}")
            if options["audit"]:
                self._audit(deck, cards)

        spreads = list(Spread.objects.all())
        if not spreads:
            errors.append("no hay tiradas")
        if sum(1 for spread in spreads if spread.is_sample) != 1:
            errors.append("debe haber exactamente una tirada de muestra")
        for spread in spreads:
            if not spread.positions.exists():
                errors.append(f"tirada {spread.slug}: sin posiciones")
                continue
            try:
                spread.full_clean()
            except ValidationError as exc:
                errors.append(f"tirada {spread.slug}: {_messages(exc)}")

        for product in Product.objects.filter(active=True, spread__isnull=True):
            errors.append(f"producto {product.slug}: activo y sin tirada")
        for product in Product.objects.filter(
            active=True, spread__isnull=False
        ).select_related("spread"):
            try:
                product.full_clean()
            except ValidationError as exc:
                errors.append(f"producto {product.slug}: {_messages(exc)}")

        for warning in warnings:
            self.stdout.write(self.style.WARNING(warning))
        for error in errors:
            self.stderr.write(self.style.ERROR(error))
        if errors:
            raise CommandError(f"{len(errors)} problema(s) en las barajas")

        self.stdout.write(
            f"barajas OK: {len(decks)} · "
            + ", ".join(
                f"{deck.slug} {DeckCard.objects.filter(deck=deck).count()} cartas"
                for deck in decks
            )
            + f" · {len(spreads)} tiradas"
        )
