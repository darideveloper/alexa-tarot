from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models

from core.models.agent import Agent
from core.models.deck import Spread

class Product(models.Model):
    class Kind(models.TextChoices):
        QUESTIONS = "questions", "Por preguntas"
        BINARY = "binary", "Sí o no"
        NARRATIVE = "narrative", "Narrativa"

    agent = models.ForeignKey(
        Agent, on_delete=models.CASCADE, related_name="products", verbose_name="agente"
    )
    slug = models.SlugField("identificador")
    name = models.CharField("nombre", max_length=80)
    kind = models.CharField("tipo", max_length=20, choices=Kind.choices, default=Kind.QUESTIONS)
    spread = models.ForeignKey(
        Spread,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="products",
        verbose_name="tirada",
        help_text="Define las posiciones y cuántas preguntas pide.",
    )
    questions = models.PositiveSmallIntegerField(
        "preguntas",
        default=0,
        help_text="Preguntas incluidas; 0 en los productos narrativos.",
    )
    price = models.DecimalField("precio", max_digits=8, decimal_places=2)
    description = models.TextField(
        "descripción para el cliente",
        blank=True,
        help_text="Texto con el que se ofrece el producto; lo siembra el catálogo.",
    )
    pay_link = models.URLField(
        "link de pago", blank=True, help_text="Link de Mercado Pago de este producto."
    )
    intake = models.JSONField(
        "datos de entrada",
        default=list,
        blank=True,
        help_text="Campos que se piden antes de cobrar (lista JSON).",
    )
    active = models.BooleanField("activo", default=True)

    class Meta:
        verbose_name = "producto"
        verbose_name_plural = "productos"
        unique_together = [("agent", "slug")]
        ordering = ["agent", "price"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price__gte=0), name="product_price_non_negative"
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(kind="narrative", questions=0)
                    | models.Q(kind__in=["questions", "binary"], questions__gt=0)
                ),
                name="product_kind_questions_coherent",
            ),
        ]

    def __str__(self):
        return f"{self.name} · ${self.price}"

    def clean(self):
        errors = {}
        if self.price is not None and Decimal(str(self.price)) % 10 != 5:
            errors["price"] = "El precio debe terminar en 5."
        if self.active and self.spread_id is None:
            errors["spread"] = "Cada producto activo necesita una tirada."
        if self.spread_id:
            spread = self.spread
            if self.kind != spread.kind:
                errors["kind"] = "El tipo debe coincidir con el de la tirada."
            slots = list(spread.positions.values_list("question_index", flat=True))
            if self.kind == self.Kind.NARRATIVE:
                if self.questions != 0:
                    errors["questions"] = "Una lectura narrativa no lleva preguntas."
                if any(slot for slot in slots):
                    errors["questions"] = "Su tirada no puede tener preguntas."
            elif self.questions != max(slots, default=0):
                errors["questions"] = (
                    f"La tirada pide {max(slots, default=0)} preguntas."
                )
        if errors:
            raise ValidationError(errors)


