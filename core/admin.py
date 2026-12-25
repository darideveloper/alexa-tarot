from django import forms
from django.contrib import admin, messages
from django.contrib.admin import RelatedOnlyFieldListFilter
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count
from django.templatetags.static import static
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html, format_html_join
from unfold.admin import StackedInline, TabularInline

from core.models import (
    Agent,
    Conversation,
    Deck,
    DeckCard,
    Job,
    Message,
    Product,
    Prompt,
    PromptVersion,
    Reading,
    Spread,
    SpreadPosition,
)
from core.services import prompts
from core.services.deck import card_image_path
from project.admin_base import ModelAdminUnfoldBase


def _card_images(cards, deck_obj):
    if not cards:
        return "—"
    figures = format_html_join(
        "",
        '<figure style="margin:0;text-align:center;width:110px;">'
        '<img src="{}" alt="{}" style="width:110px;border-radius:.35rem;{}">'
        '<figcaption style="font-size:.7rem;margin-top:.25rem;">{}</figcaption>'
        "</figure>",
        (
            (
                static(card_image_path(deck_obj, card["id"])),
                card.get("name", card["id"]),
                "transform:rotate(180deg);" if card.get("reversed") else "",
                f"{card.get('name', card['id'])} · {card.get('position', '')}"
                f"{' · invertida' if card.get('reversed') else ''}",
            )
            for card in cards
        ),
    )
    return format_html(
        '<div style="display:flex;flex-wrap:wrap;gap:.75rem;">{}</div>', figures
    )


def _card_strip(cards, deck_obj):
    """Thumbnails small enough for a changelist cell."""
    if not cards:
        return "—"
    images = format_html_join(
        "",
        '<img src="{}" alt="{}" title="{}" style="height:36px;border-radius:.2rem;{}">',
        (
            (
                static(card_image_path(deck_obj, card["id"])),
                card.get("name", card["id"]),
                f"{card.get('name', card['id'])} · {card.get('position', '')}"
                f"{' · invertida' if card.get('reversed') else ''}",
                "transform:rotate(180deg);" if card.get("reversed") else "",
            )
            for card in cards
        ),
    )
    return format_html('<div style="display:flex;gap:.25rem;">{}</div>', images)


class AgentAdminForm(forms.ModelForm):
    class Meta:
        model = Agent
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial["persona_prompt"] = prompts.prompt_text(
                "agent.persona", self.instance
            )
            self.initial["reading_prompt"] = prompts.prompt_text(
                "agent.reading", self.instance
            )

    def _validate_prompt(self, key, text):
        try:
            prompts.validate_prompt(key, text)
        except DjangoValidationError as exc:
            raise forms.ValidationError(
                exc.message_dict.get("text", exc.messages)
            )
        return text

    def clean_persona_prompt(self):
        return self._validate_prompt(
            "agent.persona", self.cleaned_data["persona_prompt"]
        )

    def clean_reading_prompt(self):
        return self._validate_prompt(
            "agent.reading", self.cleaned_data["reading_prompt"]
        )


@admin.register(Agent)
class AgentAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "psychology"
    list_display = ("name", "slug", "deck", "disclosure", "active")
    list_filter = ("active", "deck", "disclosure")
    list_select_related = ("deck",)
    search_fields = ("name", "slug")
    form = AgentAdminForm
    fieldsets = (
        (
            "Agente",
            {
                "fields": (
                    "name",
                    "slug",
                    "deck",
                    "model",
                    "disclosure",
                    "hours_start",
                    "hours_end",
                    "active",
                )
            },
        ),
        (
            "Prompts",
            {
                "fields": ("persona_prompt", "reading_prompt"),
                "description": (
                    "Se guardan en Configuración > Prompts. "
                    "Este es el mismo editor; el historial vive allá."
                ),
            },
        ),
    )

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        for key, field, name, kind in (
            ("agent.persona", "persona_prompt", "Persona de Lexa", "persona"),
            ("agent.reading", "reading_prompt", "Prompt de lectura", "reading"),
        ):
            text = getattr(obj, field)
            prompt = Prompt.objects.filter(key=key).first()
            if prompt is None:
                prompt = Prompt(
                    key=key,
                    name=name,
                    kind=kind,
                    text=text,
                    active=True,
                    updated_by=request.user,
                )
            else:
                if prompt.text == text and prompt.active:
                    continue
                prompt.text = text
                prompt.active = True
                prompt.updated_by = request.user
            prompt.full_clean()
            prompt.save()


class PromptVersionInline(StackedInline):
    model = PromptVersion
    extra = 0
    can_delete = False
    readonly_fields = ("text", "created_at", "created_by")

    def has_add_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("created_by")


@admin.register(Prompt)
class PromptAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "edit_note"
    list_display = (
        "key",
        "name",
        "kind",
        "word_count",
        "active",
        "updated_at",
        "updated_by",
    )
    list_filter = ("kind", "active")
    search_fields = ("key", "name", "text")
    readonly_fields = ("key", "kind", "updated_at", "updated_by", "word_count")
    inlines = [PromptVersionInline]
    fieldsets = (
        (None, {"fields": ("key", "name", "kind", "active", "description")}),
        ("Texto", {"fields": ("text", "word_count", "updated_at", "updated_by")}),
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(PromptVersion)
class PromptVersionAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "history"
    list_display = ("prompt", "created_at", "created_by")
    list_filter = ("prompt__kind",)
    search_fields = ("prompt__key", "prompt__name")
    readonly_fields = ("prompt", "text", "created_at", "created_by")
    actions = ("restore_version",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Restaurar esta versión")
    def restore_version(self, request, queryset):
        restored = 0
        for version in queryset.select_related("prompt"):
            version.prompt.text = version.text
            version.prompt.updated_by = request.user
            version.prompt.save()
            restored += 1
        self.message_user(
            request,
            f"{restored} prompt(s) restaurados.",
            messages.SUCCESS,
        )


@admin.register(Deck)
class DeckAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "filter_vintage"
    list_display = ("name", "slug", "active", "card_count")
    list_filter = ("active",)
    search_fields = ("name", "slug")
    readonly_fields = ("slug",)
    actions = ("deactivate", "reactivate")

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(cards_total=Count("cards"))

    @admin.display(description="Cartas", ordering="cards_total")
    def card_count(self, obj):
        return obj.cards_total

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Desactivar barajas")
    def deactivate(self, request, queryset):
        queryset.update(active=False)

    @admin.action(description="Reactivar barajas")
    def reactivate(self, request, queryset):
        queryset.update(active=True)


@admin.register(DeckCard)
class DeckCardAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "style"
    list_display = ("thumbnail", "name", "deck", "arcana", "suit", "rank", "active")
    list_filter = ("deck", "arcana", "suit", "active")
    list_select_related = ("deck",)
    search_fields = ("name", "slug")
    fieldsets = (
        ("Imagen", {"fields": ("image_preview",)}),
        (None, {"fields": ("deck", "slug", "name", "arcana", "active")}),
        ("Arcano mayor", {"fields": ("number",)}),
        ("Arcano menor", {"fields": ("suit", "rank")}),
        (
            "Al derecho",
            {"fields": ("image_description", "keywords", "meaning", "lean", "other_meaning")},
        ),
        (
            "Invertida",
            {"fields": ("image_description_reversed", "reversed_keywords", "reversed_meaning", "reversed_lean", "other_reversed_meaning")},
        ),
    )
    actions = ("deactivate", "reactivate")

    def get_readonly_fields(self, request, obj=None):
        # The slug is what stored readings cite; it is frozen after create.
        return ("deck", "slug", "image_preview") if obj else ("image_preview",)

    @admin.display(description="")
    def thumbnail(self, obj):
        return format_html(
            '<img src="{}" alt="{}" style="height:40px;border-radius:.25rem;">',
            static(card_image_path(obj.deck, obj.slug)),
            obj.name,
        )

    @admin.display(description="Vista previa")
    def image_preview(self, obj):
        if not obj or not obj.pk:
            return "Guarda la carta para ver la imagen."
        return format_html(
            '<img src="{}" alt="{}" style="width:180px;border-radius:.4rem;">',
            static(card_image_path(obj.deck, obj.slug)),
            obj.name,
        )

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Desactivar cartas")
    def deactivate(self, request, queryset):
        queryset.update(active=False)

    @admin.action(description="Reactivar cartas")
    def reactivate(self, request, queryset):
        queryset.update(active=True)


class SpreadPositionFormSet(forms.BaseInlineFormSet):
    """Validate the layout the operator is typing, before it reaches the DB."""

    def clean(self):
        super().clean()
        if any(self.errors):
            return
        slots = []
        for form in self.forms:
            cleaned = getattr(form, "cleaned_data", None)
            if not cleaned or cleaned.get("DELETE"):
                continue
            slots.append(cleaned["question_index"])
        if not slots:
            if self.instance.active:
                raise forms.ValidationError(
                    "Una tirada activa necesita al menos una posición."
                )
            return
        errors = Spread.layout_errors(self.instance.kind, slots)
        if errors:
            raise forms.ValidationError(errors)


class SpreadPositionInline(TabularInline):
    model = SpreadPosition
    formset = SpreadPositionFormSet
    extra = 0
    fields = ("order", "label", "question_index")
    ordering = ("order",)
    # The row title repeats the fields (`Consulta · 1. pasado`).
    hide_title = True


@admin.register(Spread)
class SpreadAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "view_quilt"
    list_display = (
        "name",
        "kind",
        "active",
        "position_count",
        "last_reading_cards",
    )
    list_filter = ("kind", "active")
    search_fields = ("name", "slug")
    fieldsets = (
        (
            None,
            {"fields": ("slug", "name", "description", "kind", "active")},
        ),
        ("Layout", {"fields": ("layout_preview",)}),
        ("Última lectura", {"fields": ("last_reading_preview",)}),
    )
    inlines = [SpreadPositionInline]
    actions = ("deactivate", "reactivate")

    def get_readonly_fields(self, request, obj=None):
        # The slug names the spread in `chat` and in the data migration.
        if obj:
            return ("slug", "layout_preview", "last_reading_preview")
        return ("layout_preview", "last_reading_preview")

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(positions_total=Count("positions"))

    @admin.display(description="Posiciones", ordering="positions_total")
    def position_count(self, obj):
        return obj.positions_total

    @admin.display(description="Posiciones")
    def layout_preview(self, obj):
        if not obj or not obj.pk:
            return "Guarda la tirada para ver sus posiciones."
        positions = list(obj.positions.all())
        if not positions:
            return "Sin posiciones."
        boxes = format_html_join(
            "",
            '<div style="border:1px solid var(--color-base-200);border-radius:.4rem;padding:.5rem .7rem;min-width:7rem;"><strong>{}</strong><br>{}</div>',
            ((position.order, position.label) for position in positions),
        )
        return format_html(
            '<div style="display:flex;flex-wrap:wrap;gap:.5rem;">{}</div>', boxes
        )

    @admin.display(description="Cartas de la última lectura")
    def last_reading_cards(self, obj):
        # Reading.Meta orders newest first; the spread is a mold, the cards are real.
        reading = obj.readings.first()
        return _card_strip(reading.cards, reading.deck) if reading else "—"

    @admin.display(description="")
    def last_reading_preview(self, obj):
        if not obj or not obj.pk:
            return "Guarda la tirada para ver sus lecturas."
        reading = obj.readings.first()
        if not reading:
            return "Sin lecturas todavía."
        when = timezone.localtime(reading.created_at).strftime("%d/%m/%Y %H:%M")
        return format_html(
            '<p style="margin:0 0 .5rem;">{} · {}</p>{}',
            reading.question or "Sin pregunta",
            when,
            _card_images(reading.cards, reading.deck),
        )

    def get_urls(self):
        from core.lab import lab_view

        custom = [
            path("lab/", self.admin_site.admin_view(lab_view), name="core_lab"),
        ]
        return custom + super().get_urls()

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Desactivar tiradas")
    def deactivate(self, request, queryset):
        queryset.update(active=False)

    @admin.action(description="Reactivar tiradas")
    def reactivate(self, request, queryset):
        queryset.update(active=True)


@admin.register(SpreadPosition)
class SpreadPositionAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "table_rows"
    list_display = ("spread_link", "order", "label", "question_index")
    list_filter = (("spread", RelatedOnlyFieldListFilter),)
    search_fields = ("label", "spread__name")
    list_select_related = ("spread",)
    ordering = ("spread", "order")
    list_display_links = None

    @admin.display(description="Tirada", ordering="spread__name")
    def spread_link(self, obj):
        return format_html(
            '<a href="{}">{}</a>',
            reverse("admin:core_spread_change", args=[obj.spread_id]),
            obj.spread.name,
        )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Product)
class ProductAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "sell"
    # `description` is seeded from the product catalog, not edited here.
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "agent",
                    "slug",
                    "name",
                    "kind",
                    "spread",
                    "questions",
                    "price",
                    "pay_link",
                    "intake",
                    "active",
                )
            },
        ),
    )
    list_display = ("name", "agent", "spread", "kind", "questions", "price", "active")
    list_filter = (
        ("agent", RelatedOnlyFieldListFilter),
        ("spread", RelatedOnlyFieldListFilter),
        "kind",
        "active",
    )
    search_fields = ("name", "slug")
    list_select_related = ("agent", "spread")


class ReadingInline(TabularInline):
    model = Reading
    extra = 0
    can_delete = False
    fields = (
        "product",
        "spread",
        "question_index",
        "question",
        "verdict",
        "card_images",
        "bubbles",
        "delivered_at",
    )
    readonly_fields = (
        "product",
        "spread",
        "question_index",
        "question",
        "verdict",
        "cards",
        "bubbles",
        "delivered_at",
        "card_images",
    )
    ordering = ("created_at",)

    @admin.display(description="Cartas")
    def card_images(self, obj):
        return _card_images(obj.cards, obj.deck)

    def has_add_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("product", "spread")


@admin.register(Conversation)
class ConversationAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "forum"
    list_display = ("phone", "name", "state", "product", "questions_left", "last_inbound_at", "human_mode", "needs_review")
    list_filter = (
        ("agent", RelatedOnlyFieldListFilter),
        "state",
        "human_mode",
        "needs_review",
        ("product", RelatedOnlyFieldListFilter),
        "last_inbound_at",
    )
    search_fields = ("phone", "name")
    readonly_fields = (
        "paid_at",
        "session_expires_at",
        "last_session_at",
        "questions_total",
        "questions_used",
        "last_inbound_at",
    )
    inlines = [ReadingInline]
    list_select_related = ("product",)

    @admin.display(description="Preguntas restantes")
    def questions_left(self, obj):
        return obj.questions_left


@admin.register(Message)
class MessageAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "chat"
    list_display = ("conversation", "direction", "short_body", "created_at")
    list_filter = ("direction", "created_at")
    search_fields = ("body", "wa_id", "conversation__phone", "conversation__name")
    readonly_fields = ("wa_id", "raw", "created_at")

    @admin.display(description="Texto")
    def short_body(self, obj):
        return obj.body[:80]


@admin.register(Reading)
class ReadingAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "auto_awesome"
    list_display = (
        "origin",
        "conversation",
        "deck",
        "spread",
        "product",
        "question_index",
        "verdict",
        "card_strip",
        "delivered_at",
    )
    list_filter = (
        "verdict",
        ("product", RelatedOnlyFieldListFilter),
        ("spread", RelatedOnlyFieldListFilter),
        "created_at",
    )
    list_select_related = ("conversation", "deck", "product", "spread")
    search_fields = (
        "conversation__phone",
        "conversation__name",
        "spread__name",
        "question",
    )
    readonly_fields = (
        "deck",
        "spread",
        "cards",
        "bubbles",
        "delivered_at",
        "created_at",
        "card_images",
    )
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "conversation",
                    "deck",
                    "spread",
                    "product",
                    "question_index",
                    "question",
                    "verdict",
                    "delivered_at",
                    "created_at",
                )
            },
        ),
        ("Cartas", {"fields": ("card_images", "cards")}),
        ("Burbujas", {"fields": ("bubbles",)}),
    )

    @admin.display(description="Origen")
    def origin(self, obj):
        return "Laboratorio" if obj.conversation_id is None else "WhatsApp"

    @admin.display(description="Cartas")
    def card_strip(self, obj):
        return _card_strip(obj.cards, obj.deck)

    @admin.display(description="Vista de las cartas")
    def card_images(self, obj):
        return _card_images(obj.cards, obj.deck)


@admin.register(Job)
class JobAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "pending_actions"
    list_display = ("kind", "conversation", "status", "run_at", "attempts")
    list_filter = ("status", "kind", "run_at")
    list_select_related = ("conversation",)
    search_fields = ("conversation__phone", "last_error")
    readonly_fields = ("created_at", "last_error")
