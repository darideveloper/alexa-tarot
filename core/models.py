from django.core.validators import MaxValueValidator, RegexValidator
from django.db import models, transaction
from django.utils import timezone
from django.utils.formats import date_format


class Agent(models.Model):
    class Disclosure(models.TextChoices):
        NONE = "none", "Nunca menciona IA"
        ON_ASK = "on_ask", "Si le preguntan directamente"
        FIRST_CONTACT = "first_contact", "Lo declara al inicio"

    slug = models.SlugField("identificador", unique=True)
    name = models.CharField("nombre público", max_length=80)
    persona_prompt = models.TextField(
        "prompt de personalidad",
        help_text="Se edita desde el dashboard. Cada guardado conserva una versión anterior.",
    )
    reading_prompt = models.TextField("prompt de lectura")
    model = models.CharField(
        "modelo",
        max_length=120,
        default="deepseek/deepseek-v4.1-flash",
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
    questions = models.PositiveSmallIntegerField(
        "preguntas",
        default=0,
        help_text="Preguntas incluidas; 0 en los productos narrativos.",
    )
    cards_main = models.PositiveSmallIntegerField(
        "cartas de la principal",
        default=1,
        help_text="Cartas para la pregunta que más pesa.",
    )
    cards_other = models.PositiveSmallIntegerField(
        "cartas de las demás",
        default=1,
        help_text="Cartas para cada pregunta secundaria.",
    )
    price = models.DecimalField("precio", max_digits=8, decimal_places=2)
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


class Reading(models.Model):
    class Verdict(models.TextChoices):
        YES = "si", "Sí"
        NOT_NOW = "no_por_ahora", "No por ahora"
        NOT_YET = "todavia_no", "Todavía no"
        UP_TO_YOU = "depende_de_ti", "Depende de ti"

    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="readings", verbose_name="conversación"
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
    question_index = models.PositiveSmallIntegerField(
        "número de pregunta",
        default=0,
        help_text="1..N; 0 en los productos narrativos.",
    )
    question = models.TextField("pregunta", blank=True)
    cards = models.JSONField(
        "cartas",
        help_text="Lista [{id, name, position}] de las cartas sorteadas.",
    )
    verdict = models.CharField(
        "veredicto",
        max_length=20,
        choices=Verdict.choices,
        blank=True,
        help_text="Solo en sí/no; nunca dos veredictos contradictorios.",
    )
    bubbles = models.JSONField("burbujas", default=list, blank=True)
    delivered_at = models.DateTimeField("entregada", null=True, blank=True)
    created_at = models.DateTimeField("creada", auto_now_add=True)

    class Meta:
        verbose_name = "lectura"
        verbose_name_plural = "lecturas"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["conversation", "-created_at"])]

    def __str__(self):
        who = self.conversation.name or self.conversation.phone
        if self.question_index == 0:
            kind = "muestra" if self.product_id is None else "lectura narrativa"
            return f"{who} · {kind}"
        return f"{who} · pregunta {self.question_index}"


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
