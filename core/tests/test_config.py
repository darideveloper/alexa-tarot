import json
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from core.models import (
    Deck,
    Agent,
    Conversation,
    Job,
    Product,
    Prompt,
    Reading,
    Spread,
)

class AgentVersionTests(TestCase):
    def test_each_prompt_change_is_kept(self):
        agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
            slug="tarota", name="Tarota", persona_prompt="v1", reading_prompt="r"
        )
        self.assertEqual(agent.versions.count(), 1)

        agent.persona_prompt = "v2"
        agent.save()
        agent.save()  # no prompt change: no duplicate row

        self.assertEqual(list(agent.versions.values_list("prompt", flat=True)), ["v2", "v1"])


class ProductSpreadTests(TestCase):
    def setUp(self):
        self.agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
            slug="tarota", name="Tarota", persona_prompt="p", reading_prompt="r"
        )
        self.consulta = Spread.objects.get(slug="consulta")

    def product(self, **overrides):
        data = {
            "agent": self.agent,
            "slug": "consulta",
            "name": "Consulta",
            "kind": "questions",
            "questions": 3,
            "spread": self.consulta,
            "price": "195",
        }
        data.update(overrides)
        return Product(**data)

    def test_a_matching_spread_passes(self):
        self.product().full_clean()

    def test_an_active_product_needs_a_spread(self):
        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            self.product(spread=None).full_clean()
        self.product(spread=None, active=False).full_clean()

    def test_kind_must_match_the_spread(self):
        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            self.product(kind="binary").full_clean()
        with self.assertRaises(ValidationError):
            self.product(kind="narrative", questions=0).full_clean()

    def test_questions_must_match_the_slots(self):
        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            self.product(questions=2).full_clean()
        self.product(questions=3).full_clean()

        sino = Spread.objects.get(slug="sino")
        self.product(spread=sino, kind="binary", questions=3).full_clean()
        with self.assertRaises(ValidationError):
            self.product(spread=sino, kind="binary", questions=2).full_clean()

    def test_a_narrative_product_has_no_questions(self):
        from django.core.exceptions import ValidationError

        amor = Spread.objects.get(slug="amor")
        self.product(spread=amor, kind="narrative", questions=0).full_clean()
        with self.assertRaises(ValidationError):
            self.product(spread=amor, kind="narrative", questions=1).full_clean()

    def test_admin_refuses_a_product_without_a_spread(self):
        from django.contrib.auth import get_user_model

        get_user_model().objects.create_superuser(
            "admin", "admin@example.com", "test-pass-123"
        )
        self.client.force_login(get_user_model().objects.get(username="admin"))

        response = self.client.post(
            reverse("admin:core_product_add"),
            {
                "agent": self.agent.pk,
                "slug": "qa",
                "name": "QA",
                "kind": "questions",
                "questions": 1,
                "price": "95.00",
                "pay_link": "",
                "intake": "[]",
                "active": "on",
                "_save": "",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Product.objects.filter(slug="qa").exists())
        self.assertContains(response, "necesita una tirada")


class ModelInvariantTests(TestCase):
    def setUp(self):
        self.agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
            slug="tarota", name="Tarota", persona_prompt="p", reading_prompt="r"
        )

    def test_update_fields_without_prompt_does_not_version(self):
        self.agent.persona_prompt = "v2"
        self.agent.save(update_fields=["name"])

        self.agent.refresh_from_db()
        self.assertEqual(self.agent.persona_prompt, "p")
        self.assertEqual(self.agent.versions.count(), 1)

    def test_empty_prompt_is_not_versioned(self):
        agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
            slug="otra", name="Otra", persona_prompt="", reading_prompt="r"
        )
        self.assertEqual(agent.versions.count(), 0)

        agent.persona_prompt = "v1"
        agent.save()
        self.assertEqual(agent.versions.count(), 1)

    def test_product_price_cannot_be_negative(self):
        from django.core.exceptions import ValidationError

        product = Product(agent=self.agent, slug="p", name="P", questions=1, price="-1")
        with self.assertRaises(ValidationError):
            product.full_clean()

    def test_product_kind_questions_must_be_coherent(self):
        from django.core.exceptions import ValidationError

        bad_questions = Product(agent=self.agent, slug="a", name="A", kind="questions", questions=0, price="1")
        with self.assertRaises(ValidationError):
            bad_questions.full_clean()

        bad_narrative = Product(agent=self.agent, slug="b", name="B", kind="narrative", questions=3, price="1")
        with self.assertRaises(ValidationError):
            bad_narrative.full_clean()

    def test_phone_must_be_e164_digits(self):
        from django.core.exceptions import ValidationError

        conversation = Conversation(agent=self.agent, phone="ablo")
        with self.assertRaises(ValidationError):
            conversation.full_clean()

    def test_reading_str_for_una_pregunta_and_narrative(self):
        conversation = Conversation.objects.create(
            agent=self.agent, phone="5215512345678"
        )
        una_pregunta = Reading(conversation=conversation, cards=[{"id": "mago"}])
        self.assertIn("una pregunta", str(una_pregunta))

        product = Product.objects.create(
            agent=self.agent, slug="amor", name="Amor", kind="narrative", questions=0, price="395"
        )
        narrative = Reading(conversation=conversation, product=product, cards=[{"id": "mago"}])
        self.assertIn("lectura narrativa", str(narrative))

        consulta = Spread.objects.get(slug="consulta")
        time_reading = Reading(spread=consulta, cards=[{"id": "mago"}])
        self.assertIn("tiempo", str(time_reading))

    def test_second_pending_job_is_rejected(self):
        from django.db import IntegrityError, transaction

        conversation = Conversation.objects.create(
            agent=self.agent, phone="5215512345678"
        )
        Job.objects.create(kind=Job.Kind.RESPOND, conversation=conversation)

        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                Job.objects.create(kind=Job.Kind.RESPOND, conversation=conversation)


class AgentSeedTests(TestCase):
    def test_seed_creates_lexa_with_both_prompts(self):
        call_command("seed_agent")
        agent = Agent.objects.get(slug="lexa")
        fields = json.loads(
            Path("core/fixtures/dev.json").read_text(encoding="utf-8")
        )[0]["fields"]
        self.assertEqual(agent.name, "Lexa")
        self.assertEqual(agent.persona_prompt, fields["persona_prompt"])
        self.assertEqual(agent.reading_prompt, fields["reading_prompt"])
        self.assertEqual(
            Prompt.objects.get(key="agent.persona").text,
            fields["persona_prompt"],
        )
        self.assertEqual(
            Prompt.objects.get(key="agent.reading").text,
            fields["reading_prompt"],
        )
        self.assertTrue(agent.reading_prompt)
        self.assertNotIn("PLACEHOLDER", agent.reading_prompt)
        self.assertTrue(agent.active)

    def test_seed_renames_the_existing_agent(self):
        Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
            slug="tarota",
            name="Tarota",
            persona_prompt="p",
            reading_prompt="r",
        )
        call_command("seed_agent")
        self.assertEqual(Agent.objects.count(), 1)
        agent = Agent.objects.get()
        self.assertEqual(agent.slug, "lexa")
        self.assertEqual(agent.name, "Lexa")

    def test_seed_is_idempotent(self):
        call_command("seed_agent")
        call_command("seed_agent")
        self.assertEqual(Agent.objects.filter(slug="lexa").count(), 1)


