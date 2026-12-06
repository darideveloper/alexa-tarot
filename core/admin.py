from django import forms
from django.contrib import admin
from django.contrib.admin import RelatedOnlyFieldListFilter
from django.db.models import Count
from django.urls import path

from core.models import (
    Agent,
    AgentVersion,
    Conversation,
    DeckCard,
    Job,
    Message,
    Product,
    Reading,
    Spread,
    SpreadPosition,
)
from project.admin_base import ModelAdminUnfoldBase


class AgentVersionInline(admin.StackedInline):
    model = AgentVersion
    extra = 0
    can_delete = False
    readonly_fields = ("prompt", "created_at")

    def has_add_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("agent")


@admin.register(Agent)
class AgentAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "psychology"
    list_display = ("name", "slug", "disclosure", "hours_start", "hours_end", "active")
    list_filter = ("active", "disclosure")
    search_fields = ("name", "slug")
    inlines = [AgentVersionInline]


@admin.register(DeckCard)
class DeckCardAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "style"
    list_display = ("name", "arcana", "suit", "rank", "active")
    list_filter = ("arcana", "suit", "active")
    search_fields = ("name", "slug")
    fieldsets = (
        (None, {"fields": ("slug", "name", "arcana", "active")}),
        ("Arcano mayor", {"fields": ("number",)}),
        ("Arcano menor", {"fields": ("suit", "rank")}),
        ("Al derecho", {"fields": ("keywords", "meaning", "lean", "other_meaning")}),
        (
            "Invertida",
            {"fields": ("reversed_keywords", "reversed_meaning", "reversed_lean", "other_reversed_meaning")},
        ),
    )
    actions = ("deactivate", "reactivate")

    def get_readonly_fields(self, request, obj=None):
        # The slug is what stored readings cite; it is frozen after create.
        return ("slug",) if obj else ()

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
        if self.instance.is_sample and (len(slots) != 1 or slots[0] != 1):
            errors.append("La muestra tiene una sola carta en la pregunta 1.")
        if errors:
            raise forms.ValidationError(errors)


class SpreadPositionInline(admin.TabularInline):
    model = SpreadPosition
    formset = SpreadPositionFormSet
    extra = 0
    fields = ("order", "label", "question_index")
    ordering = ("order",)


@admin.register(Spread)
class SpreadAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "view_quilt"
    list_display = ("name", "kind", "is_sample", "active", "position_count")
    list_filter = ("kind", "is_sample", "active")
    search_fields = ("name", "slug")
    inlines = [SpreadPositionInline]
    actions = ("deactivate", "reactivate")

    def get_readonly_fields(self, request, obj=None):
        # The slug names the spread in `chat` and in the data migration.
        return ("slug",) if obj else ()

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(positions_total=Count("positions"))

    @admin.display(description="Posiciones", ordering="positions_total")
    def position_count(self, obj):
        return obj.positions_total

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


@admin.register(Product)
class ProductAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "sell"
    list_display = ("name", "agent", "spread", "kind", "questions", "price", "active")
    list_filter = (
        ("agent", RelatedOnlyFieldListFilter),
        ("spread", RelatedOnlyFieldListFilter),
        "kind",
        "active",
    )
    search_fields = ("name", "slug")
    list_select_related = ("agent", "spread")


class ReadingInline(admin.TabularInline):
    model = Reading
    extra = 0
    can_delete = False
    readonly_fields = (
        "product",
        "spread",
        "question_index",
        "question",
        "verdict",
        "cards",
        "bubbles",
        "delivered_at",
    )
    ordering = ("created_at",)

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
        "sample_used_at",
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
        "spread",
        "product",
        "question_index",
        "verdict",
        "delivered_at",
    )
    list_filter = (
        "verdict",
        ("product", RelatedOnlyFieldListFilter),
        ("spread", RelatedOnlyFieldListFilter),
        "created_at",
    )
    list_select_related = ("conversation", "product", "spread")
    search_fields = (
        "conversation__phone",
        "conversation__name",
        "spread__name",
        "question",
    )
    readonly_fields = ("spread", "cards", "bubbles", "delivered_at", "created_at")

    @admin.display(description="Origen")
    def origin(self, obj):
        return "Laboratorio" if obj.conversation_id is None else "WhatsApp"


@admin.register(Job)
class JobAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "pending_actions"
    list_display = ("kind", "conversation", "status", "run_at", "attempts")
    list_filter = ("status", "kind", "run_at")
    list_select_related = ("conversation",)
    search_fields = ("conversation__phone", "last_error")
    readonly_fields = ("created_at", "last_error")
