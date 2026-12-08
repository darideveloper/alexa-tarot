from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models, transaction

from core.services.prompts import PROMPT_RULES, validate_prompt


class Prompt(models.Model):
    """One editable prompt, identified by a stable key.

    The key list is closed by `core.services.prompts.PROMPT_RULES`; the admin
    edits the text, not the key. Every text change keeps a version.
    """

    class Kind(models.TextChoices):
        PERSONA = "persona", "Persona"
        READING = "reading", "Lectura"
        INSTRUCTION = "instruccion", "Instrucción"
        VOICE = "voz", "Voz"

    key = models.CharField(
        "clave",
        max_length=80,
        unique=True,
        validators=[
            RegexValidator(
                r"^[a-z0-9_.]+$",
                "Solo minúsculas, números, puntos y guiones bajos.",
            )
        ],
        help_text="Identificador estable; no se edita desde el admin.",
    )
    name = models.CharField("nombre", max_length=120)
    kind = models.CharField("tipo", max_length=20, choices=Kind.choices)
    text = models.TextField("texto")
    description = models.TextField(
        "nota", blank=True, help_text="Para qué sirve este prompt."
    )
    active = models.BooleanField(
        "activo", default=True, help_text="Un prompt inactivo no se usa en runtime."
    )
    updated_at = models.DateTimeField("actualizado", auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="prompts_updated",
        verbose_name="actualizado por",
    )

    class Meta:
        verbose_name = "prompt"
        verbose_name_plural = "prompts"
        ordering = ["key"]

    def __str__(self):
        return f"{self.name} ({self.key})"

    @property
    def word_count(self):
        return len((self.text or "").split())

    def clean(self):
        rule = PROMPT_RULES.get(self.key)
        if rule is None:
            raise ValidationError({"key": f"Clave desconocida: {self.key}."})
        if self.kind != rule.kind:
            raise ValidationError({"kind": f"El tipo debe ser «{rule.kind}»."})
        validate_prompt(self.key, self.text)

    def save(self, *args, **kwargs):
        """Keep every prompt text that was ever live."""
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "text" not in update_fields:
            return super().save(*args, **kwargs)

        previous = None
        if self.pk:
            previous = (
                Prompt.objects.filter(pk=self.pk)
                .values_list("text", flat=True)
                .first()
            )
        with transaction.atomic():
            super().save(*args, **kwargs)
            if self.text and previous != self.text:
                PromptVersion.objects.create(
                    prompt=self, text=self.text, created_by=self.updated_by
                )

    def restore(self, version):
        self.text = version.text
        self.save()


class PromptVersion(models.Model):
    prompt = models.ForeignKey(
        Prompt,
        on_delete=models.CASCADE,
        related_name="versions",
        verbose_name="prompt",
    )
    text = models.TextField("texto")
    created_at = models.DateTimeField("creado", auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="prompt_versions",
        verbose_name="creado por",
    )

    class Meta:
        verbose_name = "versión de prompt"
        verbose_name_plural = "versiones de prompt"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.prompt.name} · {self.created_at:%Y-%m-%d %H:%M}"
