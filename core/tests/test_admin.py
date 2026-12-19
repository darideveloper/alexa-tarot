import json
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from core.models import (
    Deck,
    Agent,
    Conversation,
    Message,
    Product,
    Prompt,
    Reading,
    Spread,
)

class AdminTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model

        get_user_model().objects.create_superuser("admin", "admin@example.com", "test-pass-123")
        self.client.force_login(get_user_model().objects.get(username="admin"))

    def test_admin_index_renders_with_sidebar_links(self):
        response = self.client.get("/admin/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Conversaciones")
        self.assertContains(response, "Trabajos")
        self.assertContains(response, "Productos")

    def test_every_admin_changelist_and_add_form_renders(self):
        from django.contrib import admin
        from django.contrib.auth import get_user_model
        from django.test import RequestFactory

        request = RequestFactory().get("/admin/")
        request.user = get_user_model().objects.get(username="admin")
        for model in list(admin.site._registry):
            label = f"{model._meta.app_label}_{model._meta.model_name}"
            model_admin = admin.site._registry[model]
            with self.subTest(model=label):
                self.assertEqual(self.client.get(reverse(f"admin:{label}_changelist")).status_code, 200)
                if model_admin.has_add_permission(request):
                    self.assertEqual(self.client.get(reverse(f"admin:{label}_add")).status_code, 200)

    def test_agent_change_form_renders(self):
        agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
            slug="tarota", name="Tarota", persona_prompt="v1", reading_prompt="r"
        )

        response = self.client.get(reverse("admin:core_agent_change", args=[agent.pk]))
        html = response.content.decode()

        self.assertEqual(response.status_code, 200)
        self.assertIn("Se guardan en", html)
        self.assertIn("Configuración", html)
        self.assertIn("Prompts", html)

    def test_agent_admin_saves_the_prompt_to_the_prompt_table(self):
        fields = json.loads(
            Path("core/fixtures/dev.json").read_text(encoding="utf-8")
        )[0]["fields"]
        agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
            slug="qa-agent",
            name="QA",
            persona_prompt=fields["persona_prompt"],
            reading_prompt=fields["reading_prompt"],
        )
        Prompt.objects.create(
            key="agent.persona",
            name="Persona",
            kind="persona",
            text=fields["persona_prompt"],
        )
        Prompt.objects.create(
            key="agent.reading",
            name="Lectura",
            kind="reading",
            text=fields["reading_prompt"],
        )
        new_persona = fields["persona_prompt"].replace(
            "Identidad. ", "Identidad. Hola. ", 1
        )
        response = self.client.post(
            reverse("admin:core_agent_change", args=[agent.pk]),
            {
                "name": agent.name,
                "slug": agent.slug,
                "deck": agent.deck_id,
                "model": agent.model,
                "disclosure": agent.disclosure,
                "hours_start": agent.hours_start,
                "hours_end": agent.hours_end,
                "active": "on",
                "persona_prompt": new_persona,
                "reading_prompt": fields["reading_prompt"],
            },
        )

        self.assertEqual(response.status_code, 302)
        prompt = Prompt.objects.get(key="agent.persona")
        self.assertEqual(prompt.text, new_persona)
        self.assertEqual(prompt.versions.count(), 2)
        self.assertEqual(
            Agent.objects.get(pk=agent.pk).persona_prompt,
            new_persona,
        )

    def test_prompt_changelist_and_change_form_render(self):
        prompt = Prompt.objects.get(key="reading.instructions.binary")

        self.assertEqual(
            self.client.get(reverse("admin:core_prompt_changelist")).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(
                reverse("admin:core_prompt_change", args=[prompt.pk])
            ).status_code,
            200,
        )

    def test_prompt_admin_rejects_invalid_text(self):
        prompt = Prompt.objects.get(key="reading.instructions.binary")

        response = self.client.post(
            reverse("admin:core_prompt_change", args=[prompt.pk]),
            {
                "name": prompt.name,
                "active": "on",
                "description": "",
                "text": "x",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Falta")
        prompt.refresh_from_db()
        self.assertNotEqual(prompt.text, "x")

    def test_branding_in_admin_index(self):
        html = self.client.get("/admin/").content.decode()

        for text in (
            "Alexa Tarot — Dashboard",
            "Dashboard de operación",
            "favicon.png",
            "css/style.css",
            "translate_simplebar",
        ):
            self.assertIn(text, html)
        self.assertNotIn("logo.webp", html)

    def test_user_add_form_has_no_english_help(self):
        html = self.client.get(reverse("admin:auth_user_add")).content.decode()

        self.assertNotIn("After you've created a user", html)

    def test_conversation_change_hides_editable_json(self):
        agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
            slug="tarota", name="Tarota", persona_prompt="p", reading_prompt="r"
        )
        product = Product.objects.create(
            agent=agent, slug="consulta", name="Consulta", questions=1, price="199"
        )
        conversation = Conversation.objects.create(
            agent=agent, phone="5215512345678", product=product
        )
        Message.objects.create(
            conversation=conversation,
            wa_id="wamid.1",
            direction=Message.Direction.IN,
            body="hola",
        )
        Reading.objects.create(deck=Deck.objects.get(slug="marsella"), 
            conversation=conversation, product=product, cards=[{"id": "mago"}]
        )

        html = self.client.get(
            reverse("admin:core_conversation_change", args=[conversation.pk])
        ).content.decode()

        self.assertNotIn("readings-0-cards", html)
        self.assertNotIn("readings-0-bubbles", html)
        self.assertNotIn("messages-0-raw", html)

    def test_conversation_changelist_has_no_n_plus_one(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
            slug="tarota", name="Tarota", persona_prompt="p", reading_prompt="r"
        )
        product = Product.objects.create(
            agent=agent, slug="consulta", name="Consulta", questions=1, price="199"
        )
        url = reverse("admin:core_conversation_changelist")
        Conversation.objects.create(
            agent=agent, phone="5215512345678", product=product
        )
        self.client.get(url)  # warm up template/translation caches

        def queries():
            with CaptureQueriesContext(connection) as captured:
                self.client.get(url)
            return len(captured)

        base = queries()
        for i in range(4):
            Conversation.objects.create(
                agent=agent, phone=f"52155123456{i:02d}", product=product
            )

        self.assertEqual(queries(), base)

    def test_product_add_post_creates_product(self):
        agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
            slug="tarota", name="Tarota", persona_prompt="p", reading_prompt="r"
        )
        spread = Spread.objects.get(slug="consulta")

        response = self.client.post(
            reverse("admin:core_product_add"),
            {
                "agent": agent.pk,
                "slug": "qa",
                "name": "QA",
                "kind": "questions",
                "spread": spread.pk,
                "questions": 3,
                "price": "99.00",
                "pay_link": "",
                "intake": "[]",
                "active": "on",
                "_save": "",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(Product.objects.filter(slug="qa").exists())


class PermissionNameTests(TestCase):
    ACTIONS = ("Puede añadir", "Puede cambiar", "Puede eliminar", "Puede ver")

    def test_permission_names_are_spanish(self):
        from django.contrib.auth.models import Permission

        self.assertFalse(Permission.objects.filter(name__startswith="Can ").exists())

    def test_permission_names_use_the_translated_model_name(self):
        from django.contrib.auth.models import Permission

        for permission in Permission.objects.select_related("content_type"):
            for action in self.ACTIONS:
                if permission.name.startswith(action + " "):
                    model = permission.content_type.model_class()
                    self.assertEqual(
                        permission.name, f"{action} {model._meta.verbose_name}"
                    )


class AdminFilterTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        from django.contrib.admin import RelatedOnlyFieldListFilter
        from django.contrib import admin

        self.RelatedOnly = RelatedOnlyFieldListFilter
        self.Conversation = Conversation
        self.model_admin = admin.site._registry[Conversation]

        get_user_model().objects.create_superuser("admin", "admin@example.com", "test-pass-123")
        self.client.force_login(get_user_model().objects.get(username="admin"))

        self.agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
            slug="tarota", name="Tarota", persona_prompt="p", reading_prompt="r"
        )
        self.human = Conversation.objects.create(
            agent=self.agent, phone="5215500000001", state=Conversation.State.HUMAN
        )
        self.new = Conversation.objects.create(
            agent=self.agent, phone="5215500000002", state=Conversation.State.NEW
        )

    def test_composition(self):
        self.assertIn("state", self.model_admin.list_filter)
        self.assertIn("last_inbound_at", self.model_admin.list_filter)
        self.assertIn(("agent", self.RelatedOnly), self.model_admin.list_filter)
        self.assertFalse(self.model_admin.list_filter_submit)

    def test_state_filter_applies_over_http(self):
        response = self.client.get(
            reverse("admin:core_conversation_changelist"), {"state__exact": "humano"}
        )

        self.assertEqual(response.status_code, 200)
        ids = {obj.pk for obj in response.context["cl"].result_list}
        self.assertEqual(ids, {self.human.pk})

    def test_invalid_date_input_degrades(self):
        # Stock Django drops the bad lookup with a 302 to ?e=1 (never a 500).
        response = self.client.get(
            reverse("admin:core_conversation_changelist"),
            {"last_inbound_at__year": "not-a-year"},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)


class ProdGuardTests(TestCase):
    VALID_KEY = "a" * 60

    def _prod(self, **overrides):
        values = dict(
            DEBUG=False,
            SECRET_KEY=self.VALID_KEY,
            ALLOWED_HOSTS=["tarot.example.com"],
            CSRF_TRUSTED_ORIGINS=["https://tarot.example.com"],
            GOWA_BASE_URL="http://gowa:3000",
            GOWA_WEBHOOK_SECRET="s3cret",
        )
        values.update(overrides)
        return override_settings(**values)

    def test_valid_prod_settings_pass(self):
        with self._prod():
            call_command("check_prod_security")

    def test_placeholder_key_fails(self):
        from django.core.management.base import CommandError

        with self._prod(SECRET_KEY="change-me-" + "x" * 50):
            with self.assertRaises(CommandError):
                call_command("check_prod_security")

    def test_empty_allowed_hosts_fails(self):
        from django.core.management.base import CommandError

        with self._prod(ALLOWED_HOSTS=[]):
            with self.assertRaises(CommandError):
                call_command("check_prod_security")

    def test_empty_gowa_secret_fails(self):
        from django.core.management.base import CommandError

        with self._prod(GOWA_WEBHOOK_SECRET=""):
            with self.assertRaises(CommandError):
                call_command("check_prod_security")

    def test_empty_gowa_url_fails(self):
        from django.core.management.base import CommandError

        with self._prod(GOWA_BASE_URL=""):
            with self.assertRaises(CommandError):
                call_command("check_prod_security")


class LocaleTests(TestCase):
    def test_mo_is_compiled_and_translated(self):
        import gettext
        from pathlib import Path

        from django.conf import settings

        mo = Path(settings.BASE_DIR) / "locale/es/LC_MESSAGES/django.mo"
        self.assertTrue(mo.exists())
        with mo.open("rb") as handle:
            translations = gettext.GNUTranslations(handle)
        self.assertEqual(translations.gettext("Apply Filters"), "Aplicar filtros")
        self.assertEqual(translations.gettext("Filters"), "Filtros")
        self.assertEqual(
            translations.gettext(
                "After you've created a user, you’ll be able to edit more user options."
            ),
            "Después de crear un usuario, podrás editar más opciones del usuario.",
        )


class EnvContractTests(TestCase):
    def test_check_env_passes(self):
        call_command("check_env")


