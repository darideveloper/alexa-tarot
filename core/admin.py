from django.contrib import admin
from django.contrib.admin import RelatedOnlyFieldListFilter

from core.models import Agent, AgentVersion, Conversation, Job, Message, Product, Reading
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


@admin.register(Product)
class ProductAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "sell"
    list_display = ("name", "agent", "kind", "questions", "price", "active")
    list_filter = (("agent", RelatedOnlyFieldListFilter), "kind", "active")
    search_fields = ("name", "slug")


class ReadingInline(admin.TabularInline):
    model = Reading
    extra = 0
    can_delete = False
    readonly_fields = (
        "product",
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
        return super().get_queryset(request).select_related("product")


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
    list_display = ("conversation", "product", "question_index", "verdict", "delivered_at")
    list_filter = ("verdict", ("product", RelatedOnlyFieldListFilter), "created_at")
    list_select_related = ("conversation", "product")
    search_fields = ("conversation__phone", "conversation__name", "question")
    readonly_fields = ("cards", "bubbles", "delivered_at", "created_at")


@admin.register(Job)
class JobAdmin(ModelAdminUnfoldBase):
    sidebar_icon = "pending_actions"
    list_display = ("kind", "conversation", "status", "run_at", "attempts")
    list_filter = ("status", "kind", "run_at")
    list_select_related = ("conversation",)
    search_fields = ("conversation__phone", "last_error")
    readonly_fields = ("created_at", "last_error")
