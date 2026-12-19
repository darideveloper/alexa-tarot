from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from core.constants import LEANS, RANKS, SUITS

class DeckManager(models.Manager):
    """Lets a fixture and `dumpdata` name a deck by its slug, not its id."""

    def get_by_natural_key(self, slug):
        return self.get(slug=slug)


class Deck(models.Model):
    """A deck: its own 78 cards and its own images.

    A card slug is unique inside its deck, so two decks may share names
    (`mayor-00-loco`). Stored readings cite the deck too.
    """

    slug = models.SlugField(
        "identificador",
        unique=True,
        help_text="No cambia nunca: las lecturas guardadas lo citan.",
    )
    name = models.CharField("nombre", max_length=80)
    description = models.TextField("nota", blank=True)
    active = models.BooleanField(
        "activa", default=True, help_text="Una baraja inactiva no se ofrece."
    )

    objects = DeckManager()

    class Meta:
        verbose_name = "baraja"
        verbose_name_plural = "barajas"
        ordering = ["id"]

    def __str__(self):
        return self.name

    def natural_key(self):
        return (self.slug,)


class DeckCard(models.Model):
    """One of the 78 cards; the admin is the only editor after the seed."""

    class Arcana(models.TextChoices):
        MAYOR = "mayor", "Arcano mayor"
        MENOR = "menor", "Arcano menor"

    class Lean(models.TextChoices):
        YES = "si", "Sí"
        NO = "no", "No"
        DEPENDS = "depende", "Depende"

    deck = models.ForeignKey(
        Deck,
        on_delete=models.PROTECT,
        related_name="cards",
        verbose_name="baraja",
    )
    slug = models.SlugField(
        "identificador",
        help_text="No cambia nunca: las lecturas guardadas lo citan.",
    )
    name = models.CharField("nombre", max_length=80)
    arcana = models.CharField("arcano", max_length=10, choices=Arcana.choices)
    suit = models.CharField(
        "palo",
        max_length=10,
        choices=[(suit, suit.capitalize()) for suit in SUITS],
        blank=True,
        help_text="Solo en los menores.",
    )
    rank = models.CharField(
        "rango",
        max_length=8,
        choices=[(rank, rank.capitalize()) for rank in RANKS],
        blank=True,
        help_text="Solo en los menores.",
    )
    number = models.PositiveSmallIntegerField(
        "número", null=True, blank=True, help_text="Solo en los mayores, de 0 a 21."
    )
    keywords = models.TextField(
        "palabras clave", blank=True, help_text="Separadas por comas."
    )
    reversed_keywords = models.TextField(
        "palabras clave invertida", blank=True, help_text="Separadas por comas."
    )
    image_description = models.TextField("descripción visible", blank=True)
    image_description_reversed = models.TextField(
        "descripción visible invertida", blank=True
    )
    meaning = models.TextField("significado al derecho", blank=True)
    reversed_meaning = models.TextField("significado invertido", blank=True)
    other_meaning = models.TextField("la otra persona", blank=True)
    other_reversed_meaning = models.TextField("la otra persona (invertida)", blank=True)
    lean = models.CharField(
        "inclinación", max_length=10, choices=Lean.choices, default=Lean.DEPENDS
    )
    reversed_lean = models.CharField(
        "inclinación invertida",
        max_length=10,
        choices=Lean.choices,
        default=Lean.DEPENDS,
    )
    active = models.BooleanField(
        "activa", default=True, help_text="Una carta inactiva no sale en nuevas tiradas."
    )

    class Meta:
        verbose_name = "carta"
        verbose_name_plural = "cartas"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["deck", "slug"], name="deck_card_slug_unique"
            ),
            models.CheckConstraint(
                condition=models.Q(arcana__in=["mayor", "menor"]),
                name="deck_card_arcana_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(lean__in=list(LEANS)),
                name="deck_card_lean_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(reversed_lean__in=list(LEANS)),
                name="deck_card_reversed_lean_valid",
            ),
        ]

    def __str__(self):
        return self.name

    @staticmethod
    def split_keywords(text):
        """Comma-separated text to a clean list, the shape the prompt uses."""
        return [word.strip() for word in (text or "").split(",") if word.strip()]

    @property
    def keyword_list(self):
        return self.split_keywords(self.keywords)

    @property
    def reversed_keyword_list(self):
        return self.split_keywords(self.reversed_keywords)

    def clean(self):
        errors = {}
        if self.arcana == self.Arcana.MAYOR:
            if self.number is None or not 0 <= self.number <= 21:
                errors["number"] = "Un arcano mayor lleva un número de 0 a 21."
            if self.suit:
                errors["suit"] = "Un arcano mayor no tiene palo."
            if self.rank:
                errors["rank"] = "Un arcano mayor no tiene rango."
        elif self.arcana == self.Arcana.MENOR:
            if self.number is not None:
                errors["number"] = "Un arcano menor no lleva número."
            if self.suit not in SUITS:
                errors["suit"] = "Un arcano menor necesita un palo conocido."
            if self.rank not in RANKS:
                errors["rank"] = "Un arcano menor necesita un rango conocido."
        else:
            errors["arcana"] = "El arcano es mayor o menor."

        for field in ("name", "meaning", "reversed_meaning"):
            if not getattr(self, field).strip():
                errors[field] = "Este campo no puede quedar vacío."
        for field in ("lean", "reversed_lean"):
            if getattr(self, field) not in LEANS:
                errors[field] = "La inclinación es si, no o depende."
        if errors:
            raise ValidationError(errors)


class Spread(models.Model):
    """A layout: which positions a reading fills and how it is asked."""

    class Kind(models.TextChoices):
        QUESTIONS = "questions", "Por preguntas"
        BINARY = "binary", "Sí o no"
        NARRATIVE = "narrative", "Narrativa"

    slug = models.SlugField("identificador", unique=True)
    name = models.CharField("nombre", max_length=80)
    description = models.TextField("nota", blank=True)
    kind = models.CharField("tipo", max_length=20, choices=Kind.choices)
    is_sample = models.BooleanField(
        "es la muestra",
        default=False,
        help_text="La muestra gratis es una sola tirada.",
    )
    active = models.BooleanField(
        "activa", default=True, help_text="Una tirada inactiva no se ofrece."
    )

    class Meta:
        verbose_name = "tirada"
        verbose_name_plural = "tiradas"
        # The seeded order is the order the operator sees in `chat`.
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["is_sample"],
                condition=models.Q(is_sample=True),
                name="one_sample_spread",
            )
        ]

    def __str__(self):
        return self.name

    def question_count(self):
        return max(
            (position.question_index for position in self.positions.all()),
            default=0,
        )

    @classmethod
    def layout_errors(cls, kind, slots):
        """Layout problems for a set of question slots (shared with the admin)."""
        errors = []
        questions = sorted({slot for slot in slots if slot > 0})
        if kind == cls.Kind.NARRATIVE:
            if questions:
                errors.append("Una tirada narrativa no tiene preguntas.")
            return errors
        if not questions:
            errors.append("Solo la narrativa se tira sin preguntas.")
            return errors
        if questions != list(range(1, len(questions) + 1)):
            errors.append("Las preguntas van de 1 a N sin huecos.")
        seen_question = False
        for slot in slots:
            if slot == 0 and seen_question:
                errors.append("Las cartas sin pregunta van antes de la pregunta 1.")
                break
            if slot > 0:
                seen_question = True
        return errors

    def clean(self):
        errors = {}
        positions = list(self.positions.all()) if self.pk else []
        slots = [position.question_index for position in positions]
        if self.pk and self.active and not positions:
            errors.setdefault("active", []).append(
                "Una tirada activa necesita al menos una posición."
            )
        if self.is_sample:
            if self.kind != self.Kind.QUESTIONS:
                errors.setdefault("is_sample", []).append(
                    "La muestra es una tirada por preguntas."
                )
            if slots and (len(slots) != 1 or slots[0] != 1):
                errors.setdefault("is_sample", []).append(
                    "La muestra tiene una sola carta en la pregunta 1."
                )
        if slots:
            for message in self.layout_errors(self.kind, slots):
                errors.setdefault("kind", []).append(message)
        if errors:
            raise ValidationError(errors)


class SpreadPosition(models.Model):
    spread = models.ForeignKey(
        Spread,
        on_delete=models.CASCADE,
        related_name="positions",
        verbose_name="tirada",
    )
    order = models.PositiveSmallIntegerField(
        "orden", validators=[MinValueValidator(1)]
    )
    label = models.CharField(
        "posición", max_length=80, help_text="Se guarda tal cual en cada lectura."
    )
    question_index = models.PositiveSmallIntegerField(
        "pregunta",
        default=1,
        help_text=(
            "1..N; 0 en la narrativa y en el bloque de tiempo "
            "(pasado/presente/futuro), que va antes de la pregunta 1."
        ),
    )

    class Meta:
        verbose_name = "posición"
        verbose_name_plural = "posiciones"
        ordering = ["order"]
        unique_together = [("spread", "order")]

    def __str__(self):
        return f"{self.spread.name} · {self.order}. {self.label}"


