from django.db import models

from core.models.commerce import Product
from core.models.conversation import Conversation
from core.models.deck import Deck, Spread

class Reading(models.Model):
    class Verdict(models.TextChoices):
        YES = "si", "Sí"
        NOT_NOW = "no_por_ahora", "No por ahora"
        NOT_YET = "todavia_no", "Todavía no"

    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="readings",
        verbose_name="conversación",
    )
    deck = models.ForeignKey(
        Deck,
        on_delete=models.PROTECT,
        related_name="readings",
        verbose_name="baraja",
        help_text="La baraja con la que se leyó; fija las imágenes.",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="readings",
        verbose_name="producto",
        help_text="Vacío en la muestra gratis.",
    )
    spread = models.ForeignKey(
        Spread,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="readings",
        verbose_name="tirada",
        help_text="La tirada usada; vacía en lecturas anteriores.",
    )
    question_index = models.PositiveSmallIntegerField(
        "número de pregunta",
        default=0,
        help_text="1..N; 0 en los productos narrativos.",
    )
    question = models.TextField("pregunta", blank=True)
    cards = models.JSONField(
        "cartas",
        help_text="Lista [{id, name, position, reversed}] de las cartas sorteadas.",
    )
    verdict = models.CharField(
        "veredicto",
        max_length=20,
        choices=Verdict.choices,
        blank=True,
        help_text="Solo en sí/no; nunca dos veredictos contradictorios.",
    )
    bubbles = models.JSONField("burbujas", default=list, blank=True)
    synthesis = models.TextField(
        "síntesis",
        blank=True,
        help_text="Cierre que responde la pregunta; solo en lecturas no binarias.",
    )
    delivered_at = models.DateTimeField("entregada", null=True, blank=True)
    created_at = models.DateTimeField("creada", auto_now_add=True)

    class Meta:
        verbose_name = "lectura"
        verbose_name_plural = "lecturas"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["conversation", "-created_at"])]

    def __str__(self):
        who = (
            "Laboratorio"
            if self.conversation_id is None
            else (self.conversation.name or self.conversation.phone)
        )
        if self.question_index == 0:
            if self.product_id is not None or (
                self.spread_id is not None
                and self.spread.kind == Spread.Kind.NARRATIVE
            ):
                kind = "lectura narrativa"
            elif self.spread_id is not None and not self.spread.is_sample:
                kind = "tiempo"
            else:
                kind = "muestra"
            return f"{who} · {kind}"
        return f"{who} · pregunta {self.question_index}"


