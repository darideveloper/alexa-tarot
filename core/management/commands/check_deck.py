"""Validate the deck, the spreads and the products; read-only.

Counts are over every row: deactivating a card is a supported operation, so 78
total is the invariant and fewer than 78 active is a warning because draws can
run out of cards. Usable from CI and from `start.sh`.
"""

from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from core.constants import TOTAL_CARDS
from core.models import DeckCard, Product, Spread

MAJOR_LABELS = {
    "mayor-00-loco": "LE MAT",
    "mayor-01-bateleur": "LE BATELEUR",
    "mayor-02-papisa": "JUNON",
    "mayor-03-emperatriz": "L'IMPERATRICE",
    "mayor-04-emperador": "L'EMPEREUR",
    "mayor-05-papa": "JVPITER",
    "mayor-06-enamorado": "L'AMOUREUX",
    "mayor-07-carro": "LE CHARIOT",
    "mayor-08-justicia": "LA JUSTICE",
    "mayor-09-ermitano": "L'HERMITE",
    "mayor-10-rueda": "LA ROUE DE FORTUNE",
    "mayor-11-fuerza": "LA FORCE",
    "mayor-12-colgado": "LE PENDU",
    "mayor-13-muerte": "",
    "mayor-14-templanza": "TEMPERANCE",
    "mayor-15-diablo": "LE DIABLE",
    "mayor-16-torre": "LA MAISON DIEU",
    "mayor-17-estrella": "L'ETOILE",
    "mayor-18-luna": "LA LUNE",
    "mayor-19-sol": "LE SOLEIL",
    "mayor-20-juicio": "LE JUGEMENT",
    "mayor-21-mundo": "LE MONDE",
}

STANDARD_LABELS = {
    "mayor-02-papisa": "LA PAPESSE",
    "mayor-05-papa": "LE PAPE",
    "mayor-16-torre": "LA TOUR",
}

ACCEPTED_VARIANTS = {
    "mayor-02-papisa",
    "mayor-05-papa",
    "mayor-16-torre",
}


def _messages(exc):
    return "; ".join(exc.messages)


class Command(BaseCommand):
    help = "Revisa cartas, tiradas y productos sin escribir nada."

    def add_arguments(self, parser):
        parser.add_argument(
            "--audit",
            action="store_true",
            help="Lista las 78 cartas, sus imágenes y los rótulos Marsella.",
        )

    def _audit(self):
        image_dir = Path(settings.BASE_DIR) / "static" / "cards"
        missing = []
        variants = []
        cards = DeckCard.objects.order_by("id")
        for card in cards:
            image = image_dir / f"{card.slug}.webp"
            exists = image.is_file() and image.stat().st_size > 0
            label = MAJOR_LABELS.get(card.slug, "")
            if not exists:
                missing.append(card.slug)
            standard = STANDARD_LABELS.get(card.slug)
            if standard and label != standard:
                variants.append((card.slug, card.name, label, standard))
            shown = label or "sin rótulo" if card.arcana == "mayor" else "símbolo de palo"
            self.stdout.write(
                f"{card.slug} · {card.name} · {shown} · "
                f"{'imagen OK' if exists else 'FALTA imagen'}"
            )
        open_variants = []
        for slug, name, label, standard in variants:
            if slug in ACCEPTED_VARIANTS:
                self.stdout.write(
                    f"variante asumida: {slug} · {name} · imagen «{label}» · "
                    f"estándar «{standard}»"
                )
            else:
                open_variants.append((slug, name, label, standard))
                self.stdout.write(
                    self.style.WARNING(
                        f"variante de rótulo: {slug} · {name} · imagen «{label}» · "
                        f"estándar «{standard}»"
                    )
                )
        self.stdout.write(
            f"auditoría: {cards.count()} cartas · {len(missing)} sin imagen · "
            f"{len(open_variants)} variantes abiertas"
        )
        if missing:
            raise CommandError(f"{len(missing)} carta(s) sin imagen: {', '.join(missing)}")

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
        if options["audit"]:
            self._audit()
