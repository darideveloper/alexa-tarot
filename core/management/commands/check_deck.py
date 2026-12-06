"""Validate the deck, the spreads and the products; read-only.

Counts are over every row: deactivating a card is a supported operation, so 78
total is the invariant and fewer than 78 active is a warning because draws can
run out of cards. Usable from CI and from `start.sh`.
"""

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from core.constants import TOTAL_CARDS
from core.models import DeckCard, Product, Spread


def _messages(exc):
    return "; ".join(exc.messages)


class Command(BaseCommand):
    help = "Revisa cartas, tiradas y productos sin escribir nada."

    def handle(self, *args, **options):
        errors = []
        warnings = []

        cards = DeckCard.objects.all()
        total = cards.count()
        active = cards.filter(active=True).count()
        if total != TOTAL_CARDS:
            errors.append(f"hay {total} cartas, se esperaban {TOTAL_CARDS}")
        if total and not active:
            errors.append("no hay cartas activas: ninguna tirada puede correr")
        elif active < TOTAL_CARDS:
            warnings.append(
                f"solo {active} cartas activas: una tirada larga puede quedarse sin cartas"
            )
        for card in cards:
            try:
                card.full_clean()
            except ValidationError as exc:
                errors.append(f"carta {card.slug}: {_messages(exc)}")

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
            raise CommandError(f"{len(errors)} problema(s) en el mazo")

        self.stdout.write(
            f"mazo OK: {total} cartas ({active} activas), {len(spreads)} tiradas"
        )
