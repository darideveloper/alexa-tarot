from django.core.validators import MaxValueValidator
from django.db import models, transaction
from django.utils import timezone
from django.utils.formats import date_format

from core.models.deck import Deck

class Agent(models.Model):
    class Disclosure(models.TextChoices):
        NONE = "none", "Nunca menciona IA"
        ON_ASK = "on_ask", "Si le preguntan directamente"
        FIRST_CONTACT = "first_contact", "Lo declara al inicio"

    slug = models.SlugField("identificador", unique=True)
    name = models.CharField("nombre público", max_length=80)
    deck = models.ForeignKey(
        Deck,
        on_delete=models.PROTECT,
        related_name="agents",
        verbose_name="baraja",
        help_text="La baraja con la que lee este agente.",
    )
    persona_prompt = models.TextField(
        "prompt de personalidad",
        help_text="Se edita desde el dashboard. Cada guardado conserva una versión anterior.",
    )
    reading_prompt = models.TextField("prompt de lectura")
    model = models.CharField(
        "modelo",
        max_length=120,
        default="anthropic/claude-haiku-5.5",
        help_text="Identificador del modelo en OpenRouter.",
    )
    disclosure = models.CharField(
        "política de divulgación",
        max_length=20,
        choices=Disclosure.choices,
        default=Disclosure.NONE,
        help_text="Qué responde cuando le preguntan si es una IA.",
    )
    hours_start = models.PositiveSmallIntegerField(
        "hora de inicio",
        default=8,
        validators=[MaxValueValidator(24)],
        help_text="Hora local de inicio; fuera del rango no responde hasta la mañana.",
    )
    hours_end = models.PositiveSmallIntegerField(
        "hora de fin", default=22, validators=[MaxValueValidator(24)]
    )
    active = models.BooleanField("activo", default=True)

    class Meta:
        verbose_name = "agente"
        verbose_name_plural = "agentes"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(hours_start__lt=models.F("hours_end")),
                name="agent_hours_valid",
            )
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        """Keep every persona prompt that was ever live (plan §6).

        Restoring is copying a row from the read-only inline back into the field.
        """
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "persona_prompt" not in update_fields:
            return super().save(*args, **kwargs)

        previous = None
        if self.pk:
            previous = (
                Agent.objects.filter(pk=self.pk)
                .values_list("persona_prompt", flat=True)
                .first()
            )
        with transaction.atomic():
            super().save(*args, **kwargs)
            if self.persona_prompt and previous != self.persona_prompt:
                AgentVersion.objects.create(agent=self, prompt=self.persona_prompt)



class AgentVersion(models.Model):
    agent = models.ForeignKey(
        Agent, on_delete=models.CASCADE, related_name="versions", verbose_name="agente"
    )
    prompt = models.TextField("prompt")
    created_at = models.DateTimeField("creado", auto_now_add=True)

    class Meta:
        verbose_name = "versión de personalidad"
        verbose_name_plural = "versiones de personalidad"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        when = date_format(timezone.localtime(self.created_at), "SHORT_DATETIME_FORMAT")
        return f"{self.agent.name} · {when}"


