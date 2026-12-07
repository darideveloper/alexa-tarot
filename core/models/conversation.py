from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

from core.models.agent import Agent
from core.models.commerce import Product

class Conversation(models.Model):
    class State(models.TextChoices):
        NEW = "nuevo", "Nuevo"
        SELLING = "vendiendo", "Vendiendo"
        AWAITING_PAYMENT = "esperando_pago", "Esperando pago"
        READING = "en_lectura", "En lectura"
        DELIVERED = "entregada", "Entregada"
        HUMAN = "humano", "Humano"

    agent = models.ForeignKey(
        Agent, on_delete=models.CASCADE, related_name="conversations", verbose_name="agente"
    )
    phone = models.CharField(
        "teléfono",
        max_length=20,
        db_index=True,
        validators=[RegexValidator(r"^\d{8,20}$", "E.164 sin +: solo dígitos, 8–20.")],
        help_text="E.164 sin el signo +.",
    )
    name = models.CharField("nombre", max_length=80, blank=True)
    birthdate = models.DateField("fecha de nacimiento", null=True, blank=True)
    situation = models.TextField("situación", blank=True)
    state = models.CharField(
        "estado", max_length=20, choices=State.choices, default=State.NEW, db_index=True
    )
    summary = models.TextField(
        "resumen rodante", blank=True, help_text="Resumen rodante que se inyecta al prompt."
    )
    last_inbound_at = models.DateTimeField("último mensaje entrante", default=timezone.now)
    human_mode = models.BooleanField(
        "modo humano", default=False, help_text="Pausa el bot: los mensajes los contestas tú."
    )
    needs_review = models.BooleanField(
        "revisar",
        default=False,
        help_text="Marcada automáticamente al superar 30 mensajes por hora.",
    )
    sample_used_at = models.DateTimeField(
        "muestra usada",
        null=True,
        blank=True,
        help_text="La muestra gratis es una sola vez por número, para siempre.",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversations",
        verbose_name="producto comprado",
    )
    questions_total = models.PositiveSmallIntegerField("preguntas totales", default=0)
    questions_used = models.PositiveSmallIntegerField("preguntas usadas", default=0)
    session_expires_at = models.DateTimeField(
        "vence la sesión",
        null=True,
        blank=True,
        help_text="24 h desde el pago; lo no usado se pierde.",
    )
    paid_at = models.DateTimeField("pagado", null=True, blank=True)
    last_session_at = models.DateTimeField("última lectura", null=True, blank=True)

    class Meta:
        verbose_name = "conversación"
        verbose_name_plural = "conversaciones"
        unique_together = [("agent", "phone")]
        ordering = ["-last_inbound_at", "-id"]
        indexes = [models.Index(fields=["agent", "-last_inbound_at"])]

    def __str__(self):
        return f"{self.name or self.phone} · {self.get_state_display()}"

    @property
    def questions_left(self):
        return max(self.questions_total - self.questions_used, 0)

    @property
    def sample_available(self):
        return self.sample_used_at is None


class Message(models.Model):
    class Direction(models.TextChoices):
        IN = "in", "Entrante"
        OUT = "out", "Saliente"

    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages", verbose_name="conversación"
    )
    wa_id = models.CharField("id de WhatsApp", max_length=255, unique=True)
    direction = models.CharField("dirección", max_length=3, choices=Direction.choices)
    body = models.TextField("texto")
    raw = models.JSONField("payload original", default=dict, blank=True)
    created_at = models.DateTimeField("creado", auto_now_add=True)

    class Meta:
        verbose_name = "mensaje"
        verbose_name_plural = "mensajes"
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["conversation", "created_at"])]

    def __str__(self):
        return f"{self.get_direction_display()}: {self.body[:60]}"


class Job(models.Model):
    class Kind(models.TextChoices):
        RESPOND = "respond", "Responder"
        DELIVER = "deliver", "Entregar lectura"
        SUMMARIZE = "summarize", "Resumir"

    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente"
        RUNNING = "running", "Ejecutando"
        DONE = "done", "Terminado"
        FAILED = "failed", "Fallido"

    kind = models.CharField("tipo", max_length=20, choices=Kind.choices)
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="jobs",
        verbose_name="conversación",
    )
    payload = models.JSONField("carga", default=dict, blank=True)
    run_at = models.DateTimeField("ejecutar a las", default=timezone.now)
    status = models.CharField(
        "estado", max_length=20, choices=Status.choices, default=Status.PENDING
    )
    started_at = models.DateTimeField("iniciado", null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(
        "intentos", default=0, help_text="Reintentos; al quinto pasa a fallido."
    )
    last_error = models.TextField("último error", blank=True)
    created_at = models.DateTimeField("creado", auto_now_add=True)

    class Meta:
        verbose_name = "trabajo"
        verbose_name_plural = "trabajos"
        ordering = ["run_at", "id"]
        indexes = [models.Index(fields=["status", "run_at"])]
        constraints = [
            models.UniqueConstraint(
                fields=["conversation", "kind"],
                condition=models.Q(status="pending"),
                name="one_pending_per_kind",
            )
        ]

    def __str__(self):
        return f"{self.get_kind_display()} · {self.get_status_display()}"
