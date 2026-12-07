import json
import random
import re
import tempfile
from datetime import datetime, timedelta
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

import requests

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.constants import LEANS, RANKS, SUITS, TOTAL_CARDS
from core.management.commands import seed_deck
from core.models import (
    Agent,
    Conversation,
    DeckCard,
    Job,
    Message,
    Product,
    Reading,
    Spread,
    SpreadPosition,
)
from core.services import deck, gowa, llm, reading
from core.services.queue import next_run_at

SECRET = "test-secret"
PAYLOAD = {
    "event": "message",
    "device_id": "dev-1",
    "payload": {
        "id": "wamid.1",
        "chat_id": "5215512345678@s.whatsapp.net",
        "from": "5215512345678@s.whatsapp.net",
        "from_name": "Ana",
        "body": "hola",
        "from_me": False,
    },
}


def payload(wa_id="wamid.1", body="hola", **overrides):
    data = json.loads(json.dumps(PAYLOAD))
    data["payload"].update({"id": wa_id, "body": body, **overrides})
    return data


class GowaParseTests(TestCase):
    def test_parses_gowa_envelope(self):
        [inbound] = gowa.parsear(PAYLOAD)
        self.assertEqual(inbound.wa_id, "wamid.1")
        self.assertEqual(inbound.phone, "5215512345678")
        self.assertEqual(inbound.body, "hola")
        self.assertEqual(inbound.from_name, "Ana")
        self.assertFalse(inbound.from_me)

    def test_parses_baileys_shape(self):
        data = {
            "key": {"id": "abc", "remoteJid": "5215512345678@s.whatsapp.net", "fromMe": True},
            "message": {"conversation": "texto"},
            "pushName": "Ana",
        }
        [inbound] = gowa.parsear(data)
        self.assertEqual((inbound.wa_id, inbound.phone, inbound.body), ("abc", "5215512345678", "texto"))
        self.assertTrue(inbound.from_me)

    def test_ignores_groups_and_non_text(self):
        self.assertEqual(gowa.parsear(payload(chat_id="12345@g.us")), [])
        self.assertEqual(gowa.parsear({"event": "message", "payload": {"id": "x", "chat_id": "1@s.whatsapp.net"}}), [])
        self.assertEqual(gowa.parsear({"event": "presence"}), [])

    def test_ignores_channels_and_broadcasts(self):
        self.assertEqual(gowa.parsear(payload(chat_id="120363123456789012@newsletter")), [])
        self.assertEqual(gowa.parsear(payload(chat_id="120363123456789012@broadcast")), [])

    def test_string_false_from_me_is_inbound(self):
        [inbound] = gowa.parsear(payload(from_me="false"))
        self.assertFalse(inbound.from_me)

    def test_wrong_field_types_never_raise(self):
        self.assertEqual(
            gowa.parsear(
                {
                    "event": "message",
                    "payload": {
                        "id": "x",
                        "chat_id": "1@s.whatsapp.net",
                        "message": {"extendedTextMessage": "boom"},
                    },
                }
            ),
            [],
        )
        self.assertEqual(
            gowa.parsear(
                {"event": "message", "payload": {"id": "x", "chat_id": "1@s.whatsapp.net", "message": "boom"}}
            ),
            [],
        )


@override_settings(GOWA_WEBHOOK_SECRET=SECRET)
class WebhookTests(TestCase):
    def setUp(self):
        self.agent = Agent.objects.create(
            slug="tarota",
            name="Tarota",
            persona_prompt="persona",
            reading_prompt="lectura",
            hours_start=0,
            hours_end=24,
        )
        self.url = reverse("gowa-webhook")

    def post(self, data, secret=SECRET):
        headers = {"HTTP_X_WEBHOOK_SECRET": secret} if secret is not None else {}
        return self.client.post(self.url, data=json.dumps(data), content_type="application/json", **headers)

    def test_stores_message_and_enqueues_one_job(self):
        response = self.post(PAYLOAD)
        self.assertEqual(response.status_code, 200)
        conversation = Conversation.objects.get(phone="5215512345678")
        self.assertEqual(conversation.name, "Ana")
        self.assertEqual(conversation.messages.count(), 1)
        self.assertEqual(Job.objects.filter(status=Job.Status.PENDING, kind=Job.Kind.RESPOND).count(), 1)
        job = Job.objects.get()
        self.assertGreater(job.run_at, timezone.now() + timedelta(seconds=9))

    def test_duplicate_webhook_is_idempotent(self):
        self.post(PAYLOAD)
        first_job = Job.objects.get()
        conversation = Conversation.objects.get()
        first_inbound = conversation.last_inbound_at
        first_run_at = first_job.run_at

        self.post(PAYLOAD)

        self.assertEqual(Message.objects.count(), 1)
        self.assertEqual(Job.objects.get().pk, first_job.pk)
        conversation.refresh_from_db()
        first_job.refresh_from_db()
        self.assertEqual(conversation.last_inbound_at, first_inbound)
        self.assertEqual(first_job.run_at, first_run_at)

    def test_invalid_json_returns_400(self):
        response = self.client.post(
            self.url, data="{", content_type="application/json", HTTP_X_WEBHOOK_SECRET=SECRET
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Message.objects.count(), 0)

    def test_get_is_rejected(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_no_active_agent_is_ignored(self):
        self.agent.active = False
        self.agent.save(update_fields=["active"])

        response = self.post(PAYLOAD)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Message.objects.count(), 0)

    def test_newsletter_is_ignored(self):
        self.post(payload(chat_id="120363123456789012@newsletter"))
        self.assertEqual(Message.objects.count(), 0)

    def test_rate_limit_flags_the_conversation(self):
        conversation = Conversation.objects.create(
            agent=self.agent, phone="5215512345678", last_inbound_at=timezone.now()
        )
        for i in range(30):
            Message.objects.create(
                conversation=conversation,
                wa_id=f"wamid.old.{i}",
                direction=Message.Direction.IN,
                body="spam",
            )

        response = self.post(payload("wamid.31", "uno más"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(conversation.messages.count(), 30)
        conversation.refresh_from_db()
        self.assertTrue(conversation.needs_review)
        self.assertFalse(Job.objects.exists())

    def test_burst_collapses_into_one_pending_job(self):
        self.post(payload("wamid.1", "hola"))
        self.post(payload("wamid.2", "sigues ahí"))
        self.post(payload("wamid.3", "quiero una consulta"))

        self.assertEqual(Message.objects.count(), 3)
        self.assertEqual(Job.objects.filter(kind=Job.Kind.RESPOND).count(), 1)

    def test_rejects_bad_secret(self):
        self.assertEqual(self.post(PAYLOAD, secret="nope").status_code, 403)
        self.assertEqual(Message.objects.count(), 0)

    def test_ignores_own_messages_and_groups(self):
        self.post(payload("wamid.9", from_me=True))
        self.post(payload("wamid.10", chat_id="123@g.us"))
        self.assertEqual(Message.objects.count(), 0)
        self.assertEqual(Job.objects.count(), 0)

    @override_settings(GOWA_WEBHOOK_SECRET="")
    def test_without_configured_secret_and_not_debug_is_503(self):
        with override_settings(DEBUG=False):
            self.assertEqual(self.post(PAYLOAD, secret=None).status_code, 503)


class WorkerTests(TestCase):
    def setUp(self):
        self.agent = Agent.objects.create(
            slug="tarota",
            name="Tarota",
            persona_prompt="persona",
            reading_prompt="lectura",
            hours_start=0,
            hours_end=24,
        )
        self.conversation = Conversation.objects.create(
            agent=self.agent,
            phone="5215512345678",
            last_inbound_at=timezone.now() - timedelta(minutes=1),
        )
        Message.objects.create(
            conversation=self.conversation,
            wa_id="wamid.1",
            direction=Message.Direction.IN,
            body="hola",
        )

    @patch("core.management.commands.worker.enviar")
    def test_responds_once_with_fixed_text(self, send):
        job = Job.objects.create(kind=Job.Kind.RESPOND, conversation=self.conversation)

        call_command("worker", "--once")

        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.DONE)
        out = Message.objects.get(direction=Message.Direction.OUT)
        self.assertEqual((out.body, out.wa_id.startswith("out-")), ("recibido", True))
        send.assert_called_once_with(self.conversation.phone, "recibido")
        self.assertEqual(Job.objects.count(), 1)

    @patch("core.management.commands.worker.enviar")
    def test_human_mode_skips_send(self, send):
        self.conversation.human_mode = True
        self.conversation.save(update_fields=["human_mode"])
        job = Job.objects.create(kind=Job.Kind.RESPOND, conversation=self.conversation)

        call_command("worker", "--once")

        self.assertEqual(Job.objects.get().status, Job.Status.DONE)
        self.assertFalse(Message.objects.filter(direction=Message.Direction.OUT).exists())
        send.assert_not_called()

    @patch("core.management.commands.worker.enviar")
    def test_burst_gets_exactly_one_reply(self, send):
        for i in (2, 3):
            Message.objects.create(
                conversation=self.conversation,
                wa_id=f"wamid.{i}",
                direction=Message.Direction.IN,
                body=f"mensaje {i}",
            )
        job = Job.objects.create(
            kind=Job.Kind.RESPOND,
            conversation=self.conversation,
            run_at=timezone.now() - timedelta(seconds=1),
        )

        call_command("worker", "--once")

        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.DONE)
        self.assertEqual(Message.objects.filter(direction=Message.Direction.OUT).count(), 1)
        self.assertEqual(send.call_count, 1)

    @patch("core.management.commands.worker.enviar")
    def test_stale_running_job_is_recovered(self, send):
        now = timezone.now()
        job = Job.objects.create(
            kind=Job.Kind.RESPOND,
            conversation=self.conversation,
            status=Job.Status.RUNNING,
            started_at=now - timedelta(minutes=11),
            run_at=now - timedelta(minutes=11),
        )

        call_command("worker", "--once")

        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.DONE)
        self.assertEqual(send.call_count, 1)

    @patch("core.management.commands.worker.enviar")
    def test_send_failure_retries_with_backoff(self, send):
        send.side_effect = gowa.GowaError("boom")
        job = Job.objects.create(kind=Job.Kind.RESPOND, conversation=self.conversation)

        call_command("worker", "--once")

        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.PENDING)
        self.assertEqual(job.attempts, 1)
        self.assertTrue(job.last_error.startswith("GowaError:"))
        self.assertGreaterEqual(job.run_at, timezone.now() + timedelta(seconds=50))
        self.assertFalse(Message.objects.filter(direction=Message.Direction.OUT).exists())

    @patch("core.management.commands.worker.enviar")
    def test_fifth_failure_marks_job_failed(self, send):
        send.side_effect = gowa.GowaError("boom")
        job = Job.objects.create(
            kind=Job.Kind.RESPOND, conversation=self.conversation, attempts=4
        )

        call_command("worker", "--once")

        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.FAILED)
        self.assertEqual(job.attempts, 5)

    @patch("core.management.commands.worker.enviar")
    def test_failure_merges_into_a_newer_pending_burst(self, send):
        from core.management.commands.worker import Command

        send.side_effect = gowa.GowaError("boom")
        now = timezone.now()
        claimed = Job.objects.create(
            kind=Job.Kind.RESPOND,
            conversation=self.conversation,
            status=Job.Status.RUNNING,
            started_at=now,
            run_at=now - timedelta(minutes=2),
        )
        sibling = Job.objects.create(
            kind=Job.Kind.RESPOND, conversation=self.conversation, run_at=now
        )

        Command()._run(claimed)  # no exception, no IntegrityError

        claimed.refresh_from_db()
        sibling.refresh_from_db()
        self.assertEqual(claimed.status, Job.Status.DONE)
        self.assertEqual(sibling.status, Job.Status.PENDING)
        self.assertEqual(Job.objects.filter(status=Job.Status.PENDING).count(), 1)


class GowaSendTests(TestCase):
    @override_settings(GOWA_BASE_URL="")
    @patch("core.services.gowa.requests.post")
    def test_empty_base_url_is_dry_run(self, post):
        self.assertIsNone(gowa.enviar("5215512345678", "hola"))
        post.assert_not_called()

    @override_settings(GOWA_BASE_URL="http://gowa:3000")
    @patch("core.services.gowa.requests.post")
    def test_posts_and_returns_message_id(self, post):
        post.return_value.content = b'{"id": "m1"}'
        post.return_value.json.return_value = {"id": "m1"}

        self.assertEqual(gowa.enviar("5215512345678", "hola"), "m1")
        post.assert_called_once()
        self.assertEqual(post.call_args.kwargs["json"], {"phone": "5215512345678", "message": "hola"})

    @override_settings(GOWA_BASE_URL="http://gowa:3000")
    @patch("core.services.gowa.requests.post")
    def test_non_json_response_is_not_an_error(self, post):
        post.return_value.content = b"ok"
        post.return_value.json.side_effect = ValueError("no json")

        self.assertIsNone(gowa.enviar("5215512345678", "hola"))

    @override_settings(GOWA_BASE_URL="http://gowa:3000")
    @patch("core.services.gowa.requests.post")
    def test_request_error_becomes_gowa_error(self, post):
        import requests

        post.side_effect = requests.ConnectionError("boom")

        with self.assertRaises(gowa.GowaError):
            gowa.enviar("5215512345678", "hola")


class AgentVersionTests(TestCase):
    def test_each_prompt_change_is_kept(self):
        agent = Agent.objects.create(
            slug="tarota", name="Tarota", persona_prompt="v1", reading_prompt="r"
        )
        self.assertEqual(agent.versions.count(), 1)

        agent.persona_prompt = "v2"
        agent.save()
        agent.save()  # no prompt change: no duplicate row

        self.assertEqual(list(agent.versions.values_list("prompt", flat=True)), ["v2", "v1"])


class DeckModelTests(TestCase):
    def card(self, **overrides):
        data = {
            "slug": "qa-mayor-00",
            "name": "El Loco",
            "arcana": "mayor",
            "number": 0,
            "keywords": "comienzo, libertad",
            "reversed_keywords": "miedo",
            "meaning": "Un comienzo.",
            "reversed_meaning": "Un aviso.",
            "lean": "depende",
            "reversed_lean": "no",
        }
        data.update(overrides)
        return DeckCard(**data)

    def spread(self, slug="qa-consulta", kind="questions", **overrides):
        return Spread.objects.create(slug=slug, name=slug.title(), kind=kind, **overrides)

    def test_major_and_minor_are_coherent(self):
        self.card().full_clean()
        minor = self.card(
            slug="qa-copas-01", name="As de Copas", arcana="menor", number=None,
            suit="copas", rank="01",
        )
        minor.full_clean()

    def test_major_needs_a_number_and_no_suit_or_rank(self):
        from django.core.exceptions import ValidationError

        for overrides in (
            {"number": None},
            {"number": 22},
            {"suit": "copas"},
            {"rank": "01"},
            {"arcana": "otro"},
        ):
            with self.subTest(overrides=overrides):
                with self.assertRaises(ValidationError):
                    self.card(**overrides).full_clean()

    def test_minor_needs_suit_and_rank_and_no_number(self):
        from django.core.exceptions import ValidationError

        minor = {
            "slug": "qa-copas-01", "name": "As de Copas", "arcana": "menor",
            "suit": "copas", "rank": "01", "number": None,
        }
        self.card(**minor).full_clean()
        for overrides in (
            {"number": 1},
            {"suit": ""},
            {"rank": "as"},
        ):
            with self.subTest(overrides=overrides):
                with self.assertRaises(ValidationError):
                    self.card(**{**minor, **overrides}).full_clean()

    def test_lean_must_be_in_the_closed_set(self):
        from django.core.exceptions import ValidationError

        for overrides in ({"lean": "quizá"}, {"reversed_lean": ""}):
            with self.subTest(overrides=overrides):
                with self.assertRaises(ValidationError):
                    self.card(**overrides).full_clean()

    def test_empty_text_is_rejected(self):
        from django.core.exceptions import ValidationError

        for field in ("name", "meaning", "reversed_meaning"):
            with self.subTest(field=field):
                with self.assertRaises(ValidationError):
                    self.card(**{field: "  "}).full_clean()

    def test_keywords_split_on_commas(self):
        card = self.card(keywords=" comienzo , libertad,, fe ", reversed_keywords="")
        self.assertEqual(card.keyword_list, ["comienzo", "libertad", "fe"])
        self.assertEqual(card.reversed_keyword_list, [])

    def test_dead_card_counts_are_gone(self):
        fields = {field.name for field in Product._meta.get_fields()}
        self.assertNotIn("cards_main", fields)
        self.assertNotIn("cards_other", fields)
        self.assertIn("spread", fields)

    def test_a_spread_without_positions(self):
        from django.core.exceptions import ValidationError

        spread = self.spread(slug="qa-vacia")
        with self.assertRaises(ValidationError):
            spread.full_clean()

        Spread.objects.filter(pk=spread.pk).update(active=False)
        spread.refresh_from_db()
        spread.full_clean()

    def test_time_group_goes_before_the_questions(self):
        from django.core.exceptions import ValidationError

        spread = self.spread()
        SpreadPosition.objects.create(spread=spread, order=1, label="respuesta", question_index=1)
        SpreadPosition.objects.create(spread=spread, order=2, label="pasado", question_index=0)
        with self.assertRaises(ValidationError):
            spread.full_clean()

        SpreadPosition.objects.filter(spread=spread, order=1).update(question_index=0)
        SpreadPosition.objects.filter(spread=spread, order=2).update(question_index=1)
        spread.full_clean()

    def test_spread_question_slots_are_contiguous(self):
        from django.core.exceptions import ValidationError

        spread = self.spread()
        SpreadPosition.objects.create(spread=spread, order=1, label="pasado", question_index=1)
        SpreadPosition.objects.create(spread=spread, order=2, label="respuesta", question_index=3)
        with self.assertRaises(ValidationError):
            spread.full_clean()

        SpreadPosition.objects.filter(spread=spread, order=2).update(question_index=2)
        spread.full_clean()

    def test_narrative_has_no_questions(self):
        from django.core.exceptions import ValidationError

        spread = self.spread(slug="qa-amor", kind="narrative")
        SpreadPosition.objects.create(spread=spread, order=1, label="El vínculo", question_index=1)
        with self.assertRaises(ValidationError):
            spread.full_clean()

        SpreadPosition.objects.filter(spread=spread).update(question_index=0)
        spread.full_clean()

    def test_questions_spread_needs_slots(self):
        from django.core.exceptions import ValidationError

        spread = self.spread()
        SpreadPosition.objects.create(spread=spread, order=1, label="El vínculo", question_index=0)
        with self.assertRaises(ValidationError):
            spread.full_clean()

    def test_sample_is_one_position_in_slot_one(self):
        from django.core.exceptions import ValidationError

        Spread.objects.filter(is_sample=True).update(is_sample=False)
        sample = self.spread(slug="qa-muestra", is_sample=True)
        SpreadPosition.objects.create(spread=sample, order=1, label="la situación", question_index=1)
        sample.full_clean()

        SpreadPosition.objects.create(spread=sample, order=2, label="respuesta", question_index=1)
        with self.assertRaises(ValidationError):
            sample.full_clean()

    def test_sample_must_ask_questions(self):
        from django.core.exceptions import ValidationError

        sample = Spread(
            slug="qa-muestra", name="Muestra", kind="binary", is_sample=True
        )
        with self.assertRaises(ValidationError):
            sample.full_clean()

    def test_only_one_sample_spread(self):
        from django.db import IntegrityError, transaction

        self.assertEqual(Spread.objects.filter(is_sample=True).count(), 1)
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                Spread.objects.create(
                    slug="qa-otra", name="Otra", kind="questions", is_sample=True
                )

    def test_position_order_is_unique_per_spread(self):
        from django.db import IntegrityError, transaction

        spread = self.spread()
        SpreadPosition.objects.create(spread=spread, order=1, label="pasado", question_index=1)
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                SpreadPosition.objects.create(
                    spread=spread, order=1, label="futuro", question_index=2
                )


class DeckAdminTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model

        get_user_model().objects.create_superuser(
            "admin", "admin@example.com", "test-pass-123"
        )
        self.client.force_login(get_user_model().objects.get(username="admin"))

    def test_cards_and_spreads_are_in_the_sidebar(self):
        from django.contrib import admin

        html = self.client.get("/admin/").content.decode()
        for text in ("Mazo", "Cartas", "Tiradas"):
            self.assertIn(text, html)
        for model in (DeckCard, Spread):
            self.assertIn(model, admin.site._registry)
            label = f"{model._meta.app_label}_{model._meta.model_name}"
            self.assertEqual(
                self.client.get(reverse(f"admin:{label}_changelist")).status_code, 200
            )
            self.assertEqual(
                self.client.get(reverse(f"admin:{label}_add")).status_code, 200
            )

    def test_card_changelist_lists_the_seeded_deck(self):
        response = self.client.get(reverse("admin:core_deckcard_changelist"))

        self.assertContains(response, "El Loco")
        self.assertContains(response, "Arcano mayor")

    def test_delete_is_disabled(self):
        from django.contrib import admin
        from django.test import RequestFactory

        request = RequestFactory().get("/admin/")
        self.assertFalse(admin.site._registry[DeckCard].has_delete_permission(request))
        self.assertFalse(admin.site._registry[Spread].has_delete_permission(request))

    def test_slug_is_readonly_only_on_change(self):
        from django.contrib import admin
        from django.test import RequestFactory

        request = RequestFactory().get("/admin/")
        model_admin = admin.site._registry[DeckCard]
        card = DeckCard.objects.get(slug="mayor-00-loco")
        self.assertNotIn("slug", model_admin.get_readonly_fields(request))
        self.assertEqual(model_admin.get_readonly_fields(request, card), ("slug", "image_preview"))

        html = self.client.get(
            reverse("admin:core_deckcard_change", args=[card.pk])
        ).content.decode()
        self.assertNotIn('name="slug"', html)

    def test_spread_slug_is_readonly_only_on_change(self):
        from django.contrib import admin
        from django.test import RequestFactory

        request = RequestFactory().get("/admin/")
        model_admin = admin.site._registry[Spread]
        spread = Spread.objects.get(slug="sino")
        self.assertNotIn("slug", model_admin.get_readonly_fields(request))
        self.assertEqual(
            model_admin.get_readonly_fields(request, spread),
            ("slug", "layout_preview", "last_reading_preview"),
        )

        html = self.client.get(
            reverse("admin:core_spread_change", args=[spread.pk])
        ).content.decode()
        self.assertNotIn('name="slug"', html)

    def test_card_actions_toggle_active(self):
        from django.contrib import admin
        from django.test import RequestFactory

        request = RequestFactory().get("/admin/")
        model_admin = admin.site._registry[DeckCard]
        cards = DeckCard.objects.filter(slug="mayor-00-loco")

        model_admin.deactivate(request, cards)
        self.assertFalse(DeckCard.objects.get(slug="mayor-00-loco").active)
        model_admin.reactivate(request, cards)
        self.assertTrue(DeckCard.objects.get(slug="mayor-00-loco").active)

    def test_spread_list_shows_the_position_count(self):
        from django.contrib import admin
        from django.test import RequestFactory

        request = RequestFactory().get("/admin/")
        model_admin = admin.site._registry[Spread]
        queryset = model_admin.get_queryset(request)
        spread = queryset.get(slug="consulta")

        self.assertEqual(model_admin.position_count(spread), 6)

    def post_spread(self, positions, **overrides):
        data = {
            "slug": "qa-tirada",
            "name": "QA",
            "kind": "questions",
            "description": "",
            "active": "on",
            "positions-TOTAL_FORMS": str(len(positions)),
            "positions-INITIAL_FORMS": "0",
            "positions-MIN_NUM_FORMS": "0",
            "positions-MAX_NUM_FORMS": "1000",
            "_save": "",
        }
        for index, (label, question_index) in enumerate(positions):
            data[f"positions-{index}-order"] = str(index + 1)
            data[f"positions-{index}-label"] = label
            data[f"positions-{index}-question_index"] = str(question_index)
        data.update(overrides)
        return self.client.post(reverse("admin:core_spread_add"), data)

    def test_inline_saves_the_positions(self):
        response = self.post_spread([("pasado", 1), ("respuesta", 2)])

        self.assertEqual(response.status_code, 302)
        spread = Spread.objects.get(slug="qa-tirada")
        self.assertEqual(
            list(spread.positions.values_list("order", "label", "question_index")),
            [(1, "pasado", 1), (2, "respuesta", 2)],
        )

    def test_inline_saves_a_time_group_before_the_questions(self):
        response = self.post_spread([("pasado", 0), ("respuesta", 1)])

        self.assertEqual(response.status_code, 302)
        spread = Spread.objects.get(slug="qa-tirada")
        self.assertEqual(
            list(spread.positions.values_list("order", "label", "question_index")),
            [(1, "pasado", 0), (2, "respuesta", 1)],
        )

    def test_inline_refuses_a_time_group_after_a_question(self):
        response = self.post_spread([("respuesta", 1), ("pasado", 0)])

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Spread.objects.filter(slug="qa-tirada").exists())
        self.assertContains(response, "van antes de la pregunta 1")

    def test_inline_refuses_a_narrative_with_a_question_slot(self):
        response = self.post_spread([("El vínculo", 1)], kind="narrative")

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Spread.objects.filter(slug="qa-tirada").exists())
        self.assertContains(response, "Una tirada narrativa no tiene preguntas")

    def test_inline_refuses_an_empty_active_spread(self):
        response = self.post_spread([])

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Spread.objects.filter(slug="qa-tirada").exists())
        self.assertContains(response, "al menos una posición")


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
        agent = Agent.objects.create(
            slug="tarota", name="Tarota", persona_prompt="v1", reading_prompt="r"
        )

        response = self.client.get(reverse("admin:core_agent_change", args=[agent.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertIn("versiones de personalidad", response.content.decode().lower())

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
        agent = Agent.objects.create(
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
        Reading.objects.create(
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

        agent = Agent.objects.create(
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
        agent = Agent.objects.create(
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

        self.agent = Agent.objects.create(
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


class ProductSpreadTests(TestCase):
    def setUp(self):
        self.agent = Agent.objects.create(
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
            "price": "199",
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
                "price": "99.00",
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
        self.agent = Agent.objects.create(
            slug="tarota", name="Tarota", persona_prompt="p", reading_prompt="r"
        )

    def test_update_fields_without_prompt_does_not_version(self):
        self.agent.persona_prompt = "v2"
        self.agent.save(update_fields=["name"])

        self.agent.refresh_from_db()
        self.assertEqual(self.agent.persona_prompt, "p")
        self.assertEqual(self.agent.versions.count(), 1)

    def test_empty_prompt_is_not_versioned(self):
        agent = Agent.objects.create(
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

    def test_reading_str_for_sample_and_narrative(self):
        conversation = Conversation.objects.create(
            agent=self.agent, phone="5215512345678"
        )
        sample = Reading(conversation=conversation, cards=[{"id": "mago"}])
        self.assertIn("muestra", str(sample))

        product = Product.objects.create(
            agent=self.agent, slug="amor", name="Amor", kind="narrative", questions=0, price="399"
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


class ScheduleTests(TestCase):
    def setUp(self):
        self.agent = Agent.objects.create(
            slug="tarota", name="Tarota", persona_prompt="p", reading_prompt="r", hours_start=8, hours_end=22
        )

    def test_inside_hours_delays_the_burst(self):
        tz = ZoneInfo("America/Mexico_City")
        noon = datetime(2026, 12, 4, 12, 0, tzinfo=tz)
        with patch("core.services.queue.timezone.now", return_value=noon):
            run_at = next_run_at(self.agent, noon)
        self.assertGreaterEqual(run_at, noon + timedelta(seconds=10))
        self.assertLessEqual(run_at, noon + timedelta(seconds=19))

    def test_after_hours_waits_for_the_morning(self):
        tz = ZoneInfo("America/Mexico_City")
        late = datetime(2026, 12, 4, 23, 30, tzinfo=tz)
        with patch("core.services.queue.timezone.now", return_value=late):
            run_at = timezone.localtime(next_run_at(self.agent, late))
        self.assertEqual(run_at.date(), (late + timedelta(days=1)).date())
        self.assertEqual(run_at.hour, 8)

    def test_hours_boundaries(self):
        tz = ZoneInfo("America/Mexico_City")
        at_start = datetime(2026, 12, 4, 8, 0, tzinfo=tz)
        with patch("core.services.queue.timezone.now", return_value=at_start):
            run_at = next_run_at(self.agent, at_start)
        self.assertGreaterEqual(run_at, at_start + timedelta(seconds=10))
        self.assertLessEqual(run_at, at_start + timedelta(seconds=19))

        at_end = datetime(2026, 12, 4, 22, 0, tzinfo=tz)
        with patch("core.services.queue.timezone.now", return_value=at_end):
            run_at = timezone.localtime(next_run_at(self.agent, at_end))
        self.assertEqual(run_at.date(), (at_end + timedelta(days=1)).date())
        self.assertEqual(run_at.hour, 8)

    def test_before_hours_waits_for_the_same_morning(self):
        tz = ZoneInfo("America/Mexico_City")
        early = datetime(2026, 12, 4, 5, 0, tzinfo=tz)
        with patch("core.services.queue.timezone.now", return_value=early):
            run_at = timezone.localtime(next_run_at(self.agent, early))
        self.assertEqual(run_at.date(), early.date())
        self.assertEqual(run_at.hour, 8)

    def test_backlog_never_schedules_in_the_past(self):
        tz = ZoneInfo("America/Mexico_City")
        last_inbound = datetime(2026, 12, 4, 3, 0, tzinfo=tz)
        now = datetime(2026, 12, 4, 23, 0, tzinfo=tz)
        with patch("core.services.queue.timezone.now", return_value=now):
            run_at = next_run_at(self.agent, last_inbound)
        self.assertGreater(run_at, now)

    def test_inverted_hours_are_rejected(self):
        from django.core.exceptions import ValidationError

        self.agent.hours_start = 22
        self.agent.hours_end = 8
        with self.assertRaises(ValidationError):
            self.agent.full_clean()


class DeckTests(TestCase):
    """The fixture stays the canonical deck even after the DB takes over."""

    def test_rejects_a_malformed_card(self):
        card = {
            "name": "As de Copas",
            "arcana": "menor",
            "suit": "copas",
            "rank": "01",
            "keywords": ["amor"],
            "meaning": "",
            "lean": "si",
            "reversed_lean": "no",
            "reversed_keywords": ["bloqueo"],
            "reversed_meaning": "algo que no fluye",
            "other_meaning": "algo que llega",
            "other_reversed_meaning": "algo que se traba",
        }
        with self.assertRaises(seed_deck.SeedError):
            seed_deck.validate_card("copas-01", card)

    def test_majors_are_complete(self):
        data = seed_deck.load_fixture()
        majors = {
            card_id: card
            for card_id, card in data.items()
            if card.get("arcana") == "mayor"
        }
        self.assertEqual(len(majors), 22)
        self.assertEqual(
            sorted(card["number"] for card in majors.values()), list(range(22))
        )
        for card_id, card in majors.items():
            seed_deck.validate_card(card_id, card)

    def test_minors_are_14_per_suit(self):
        data = seed_deck.load_fixture()
        minors = {
            card_id: card
            for card_id, card in data.items()
            if card.get("arcana") == "menor"
        }
        self.assertEqual(len(minors), 56)
        for suit in SUITS:
            cards = {
                card_id: card
                for card_id, card in minors.items()
                if card.get("suit") == suit
            }
            self.assertEqual(len(cards), 14, suit)
            self.assertEqual(
                sorted(card["rank"] for card in cards.values()),
                sorted(RANKS),
            )
        for card_id, card in minors.items():
            seed_deck.validate_card(card_id, card)

    def test_lean_is_in_the_closed_set(self):
        data = seed_deck.load_fixture()
        for card_id, card in data.items():
            self.assertIn(card["lean"], LEANS, card_id)
            self.assertIn(card["reversed_lean"], LEANS, card_id)

    def test_every_card_has_third_person(self):
        claims = ("siente", "piensa", "quiere", "esconde", "miente", "hará")
        data = seed_deck.load_fixture()
        for card_id, card in data.items():
            for field in ("other_meaning", "other_reversed_meaning"):
                text = card[field].strip()
                self.assertTrue(text, f"{card_id} {field}")
                sentences = [
                    part for part in re.split(r"(?<=[.!?])\s+", text) if part
                ]
                self.assertIn(len(sentences), (2, 3), f"{card_id} {field}")
                for claim in claims:
                    self.assertIsNone(
                        re.search(rf"\b{claim}\b", text.lower()),
                        f"{card_id} {field}: {claim}",
                    )

    def test_no_text_asserts_third_party_intent(self):
        claims = (
            "te está ocultando",
            "no te están diciendo",
            "quién gana si",
            "no está diciendo toda la verdad",
            "usa la culpa para",
            "no está poniendo lo suyo",
            "cuidando de más",
            "usa para controlar",
            "mueve los hilos",
        )
        data = seed_deck.load_fixture()
        for card_id, card in data.items():
            for field in ("meaning", "reversed_meaning"):
                text = card[field].lower()
                for claim in claims:
                    self.assertNotIn(claim, text, f"{card_id} {field}: {claim}")

    def test_keywords_are_three(self):
        data = seed_deck.load_fixture()
        for card_id, card in data.items():
            for field in ("keywords", "reversed_keywords"):
                self.assertEqual(len(card[field]), 3, f"{card_id} {field}")

    def test_sentence_count(self):
        data = seed_deck.load_fixture()
        for card_id, card in data.items():
            for field in ("meaning", "reversed_meaning"):
                sentences = [
                    part
                    for part in re.split(r"(?<=[.!?])\s+", card[field].strip())
                    if part
                ]
                self.assertIn(len(sentences), (2, 3), f"{card_id} {field}")

    def test_rejects_a_duplicated_card_id(self):
        text = seed_deck.FIXTURE_PATH.read_text(encoding="utf-8")
        duplicate = (
            ',\n  "mayor-00-loco": {"name": "Duplicado", "arcana": "mayor", '
            '"number": 0, "keywords": ["x"], "meaning": "x", '
            '"reversed_keywords": ["x"], "reversed_meaning": "x"}\n}\n'
        )
        with tempfile.NamedTemporaryFile(
            "w", suffix=".json", delete=False, encoding="utf-8"
        ) as handle:
            handle.write(text[:-2] + duplicate)
            name = handle.name
        self.addCleanup(Path(name).unlink)
        with self.assertRaises(seed_deck.SeedError):
            seed_deck.load_fixture(Path(name))


class DeckSeedTests(TestCase):
    def seed(self, force=False):
        out = StringIO()
        call_command("seed_deck", force=force, stdout=out)
        return out.getvalue()

    def wipe(self):
        Spread.objects.all().delete()
        DeckCard.objects.all().delete()

    def test_seed_creates_the_deck_and_the_spreads(self):
        self.wipe()
        output = self.seed()

        self.assertIn("78", output)
        self.assertEqual(DeckCard.objects.count(), 78)
        self.assertEqual(DeckCard.objects.filter(arcana="mayor").count(), 22)
        self.assertEqual(Spread.objects.count(), 5)
        self.assertEqual(Spread.objects.get(is_sample=True).slug, "muestra")

        layouts = {
            spread.slug: (
                spread.kind,
                [
                    (position.order, position.label, position.question_index)
                    for position in spread.positions.all()
                ],
            )
            for spread in Spread.objects.all()
        }
        self.assertEqual(
            {slug: (kind, len(positions)) for slug, (kind, positions) in layouts.items()},
            {
                "muestra": ("questions", 1),
                "sino": ("binary", 3),
                "consulta": ("questions", 6),
                "larga": ("questions", 8),
                "amor": ("narrative", 6),
            },
        )
        self.assertEqual(
            layouts["consulta"][1],
            [
                (1, "pasado", 0),
                (2, "presente", 0),
                (3, "futuro", 0),
                (4, "respuesta", 1),
                (5, "respuesta", 2),
                (6, "respuesta", 3),
            ],
        )
        self.assertEqual(
            layouts["muestra"][1], [(1, "la situación", 1)]
        )
        self.assertEqual(
            [slot for _, _, slot in layouts["amor"][1]], [0] * 6
        )
        for spread in Spread.objects.all():
            spread.full_clean()

    def test_seed_is_idempotent(self):
        output = self.seed()

        self.assertIn("cartas: 0 nuevas, 0 actualizadas", output)
        self.assertIn("tiradas: 0 nuevas, 0 actualizadas", output)
        self.assertEqual(DeckCard.objects.count(), 78)
        self.assertEqual(Spread.objects.count(), 5)
        self.assertEqual(SpreadPosition.objects.count(), 24)

    def test_seed_keeps_edited_content(self):
        DeckCard.objects.filter(slug="mayor-00-loco").update(name="El Loco editado")

        output = self.seed()

        self.assertIn("cartas: 0 nuevas, 0 actualizadas", output)
        self.assertEqual(
            DeckCard.objects.get(slug="mayor-00-loco").name, "El Loco editado"
        )

    def test_force_overwrites_the_rows_and_the_layout(self):
        DeckCard.objects.filter(slug="mayor-00-loco").update(
            name="Editado", active=False
        )
        spread = Spread.objects.get(slug="consulta")
        spread.positions.filter(order=1).update(label="ayer")

        output = self.seed(force=True)

        self.assertIn("cartas: 0 nuevas, 78 actualizadas", output)
        card = DeckCard.objects.get(slug="mayor-00-loco")
        self.assertEqual(card.name, "El Loco")
        self.assertTrue(card.active)
        spread.refresh_from_db()
        self.assertEqual(spread.positions.count(), 6)
        self.assertEqual(spread.positions.get(order=1).label, "pasado")

    def test_seed_counts_match_the_fixture(self):
        fixture = seed_deck.load_fixture()

        self.assertEqual(len(fixture), 78)
        self.assertEqual(
            DeckCard.objects.filter(slug__in=fixture).count(), 78
        )

    def test_seeded_spreads_match_the_plan(self):
        specs = {
            spread.slug: (
                spread.kind,
                spread.question_count(),
                [(position.label, position.question_index) for position in spread.positions.all()],
            )
            for spread in Spread.objects.all()
        }

        self.assertEqual(
            {slug: (kind, questions, len(positions)) for slug, (kind, questions, positions) in specs.items()},
            {
                "muestra": ("questions", 1, 1),
                "sino": ("binary", 3, 3),
                "consulta": ("questions", 3, 6),
                "larga": ("questions", 5, 8),
                "amor": ("narrative", 0, 6),
            },
        )
        self.assertEqual(
            [label for label, _ in specs["consulta"][2]],
            ["pasado", "presente", "futuro", "respuesta", "respuesta", "respuesta"],
        )
        self.assertEqual(
            [slot for _, slot in specs["consulta"][2]], [0, 0, 0, 1, 2, 3]
        )
        self.assertEqual(
            [slot for _, slot in specs["sino"][2]], [1, 2, 3]
        )
        self.assertEqual(
            [slot for _, slot in specs["amor"][2]], [0, 0, 0, 0, 0, 0]
        )


class DrawTests(TestCase):
    def test_each_spread_draws_unique_cards_with_positions_and_orientation(self):
        expected = {"muestra": 1, "sino": 3, "consulta": 6, "larga": 8, "amor": 6}
        catalog = deck.load()
        rng = random.Random(7)
        for slug, size in expected.items():
            with self.subTest(spread=slug):
                drawn = deck.draw(slug, rng)
                self.assertEqual(len(drawn), size)
                self.assertEqual(
                    [card["position"] for card in drawn], deck.positions(slug)
                )
                ids = [card["id"] for card in drawn]
                self.assertEqual(len(ids), len(set(ids)))
                for card in drawn:
                    self.assertIn(card["id"], catalog)
                    self.assertIsInstance(card["reversed"], bool)
        first = [card["reversed"] for card in deck.draw("larga", random.Random(7))]
        second = [card["reversed"] for card in deck.draw("larga", random.Random(7))]
        self.assertEqual(first, second)

    def test_draw_fills_one_question_slot(self):
        drawn = deck.draw_spread("consulta", 0, rng=random.Random(7))
        self.assertEqual(
            [card["position"] for card in drawn], ["pasado", "presente", "futuro"]
        )

        drawn = deck.draw_spread("consulta", 1, rng=random.Random(7))
        self.assertEqual([card["position"] for card in drawn], ["respuesta"])

        spread = Spread.objects.get(slug="consulta")
        drawn = deck.draw_spread(spread, 2, rng=random.Random(7))
        self.assertEqual([card["position"] for card in drawn], ["respuesta"])
        with self.assertRaises(deck.DeckError):
            deck.draw_spread(spread, 4, rng=random.Random(7))

    def test_narrative_spread_is_one_slot_with_six_positions(self):
        drawn = deck.draw_spread("amor", rng=random.Random(7))

        self.assertEqual(len(drawn), 6)
        self.assertEqual([card["position"] for card in drawn], deck.positions("amor"))
        self.assertEqual(deck.positions("amor", 0), deck.positions("amor"))

    def test_draw_accepts_a_position_list(self):
        drawn = deck.draw(["pasado", "presente", "futuro"], random.Random(7))
        self.assertEqual(
            [card["position"] for card in drawn], ["pasado", "presente", "futuro"]
        )
        self.assertEqual(len({card["id"] for card in drawn}), 3)
        with self.assertRaises(deck.DeckError):
            deck.draw(["pasado"] * (TOTAL_CARDS + 1), random.Random(7))

    def test_draw_excludes_used_cards(self):
        first = deck.draw(["pasado", "presente"], random.Random(7))
        used = {card["id"] for card in first}
        second = deck.draw(["pasado", "presente"], random.Random(7), exclude=used)
        self.assertFalse(used & {card["id"] for card in second})
        with self.assertRaises(deck.DeckError):
            deck.draw(["pasado"], random.Random(7), exclude=set(deck.load()))

    def test_inactive_cards_never_draw(self):
        DeckCard.objects.filter(slug="mayor-00-loco").update(active=False)

        self.assertNotIn("mayor-00-loco", deck.load())
        with self.assertRaises(deck.DeckError):
            deck.card("mayor-00-loco")
        drawn = deck.draw_spread("larga", rng=random.Random(7))
        self.assertNotIn("mayor-00-loco", {card["id"] for card in drawn})

    def test_a_stored_reading_citing_an_inactive_card_still_resolves(self):
        agent = Agent.objects.create(
            slug="tarota", name="Tarota", persona_prompt="p", reading_prompt="r"
        )
        conversation = Conversation.objects.create(
            agent=agent, phone="5215512345678"
        )
        cards = [
            {
                "id": "mayor-00-loco",
                "name": "El Loco",
                "position": "la situación",
                "reversed": False,
            }
        ]
        stored = Reading.objects.create(conversation=conversation, cards=cards)

        DeckCard.objects.filter(slug="mayor-00-loco").update(active=False)

        stored.refresh_from_db()
        self.assertEqual(stored.cards, cards)

    def test_unknown_or_inactive_spread_is_a_deck_error(self):
        with self.assertRaises(deck.DeckError):
            deck.positions("no-existe")
        with self.assertRaises(deck.DeckError):
            deck.draw("no-existe", random.Random(7))

        Spread.objects.filter(slug="sino").update(active=False)
        with self.assertRaises(deck.DeckError):
            deck.draw("sino", random.Random(7))

    def test_empty_deck_says_how_to_fix_it(self):
        DeckCard.objects.all().delete()

        with self.assertRaisesMessage(deck.DeckError, "seed_deck"):
            deck.load()


class CommandTests(TestCase):
    def test_deck_command_prints_a_card(self):
        out = StringIO()
        call_command("deck", card="mayor-00-loco", stdout=out)
        text = out.getvalue()
        self.assertIn("El Loco", text)
        self.assertIn("A favor", text)
        self.assertIn("Invertida", text)

    def test_deck_command_prints_the_tendency(self):
        out = StringIO()
        call_command("deck", card="mayor-00-loco", stdout=out)
        text = out.getvalue()
        self.assertIn("tendencia: depende", text)
        self.assertIn("La otra persona", text)

    def test_draw_command_is_deterministic_with_seed(self):
        first = StringIO()
        call_command("draw", shape="amor", seed=7, stdout=first)
        second = StringIO()
        call_command("draw", shape="amor", seed=7, stdout=second)
        self.assertEqual(first.getvalue(), second.getvalue())
        self.assertIn("Tú en la relación", first.getvalue())
        self.assertIn("Hacia dónde va", first.getvalue())
        self.assertIn("tendencia:", first.getvalue())


class DeckCommandsTests(TestCase):
    def test_check_deck_passes_on_the_seeded_database(self):
        out = StringIO()

        call_command("check_deck", stdout=out)

        text = out.getvalue()
        self.assertIn("78 cartas", text)
        self.assertIn("5 tiradas", text)

    def test_an_inactive_card_is_only_a_warning(self):
        DeckCard.objects.filter(slug="mayor-00-loco").update(active=False)
        out = StringIO()

        call_command("check_deck", stdout=out)

        self.assertIn("77 cartas activas", out.getvalue())

    def test_a_missing_card_is_an_error(self):
        from django.core.management.base import CommandError

        DeckCard.objects.filter(slug="mayor-00-loco").delete()

        with self.assertRaises(CommandError):
            call_command("check_deck", stdout=StringIO(), stderr=StringIO())

    def test_an_incoherent_card_is_an_error(self):
        from django.core.management.base import CommandError

        DeckCard.objects.filter(slug="mayor-00-loco").update(meaning="")
        err = StringIO()

        with self.assertRaises(CommandError):
            call_command("check_deck", stdout=StringIO(), stderr=err)
        self.assertIn("mayor-00-loco", err.getvalue())

    def test_a_spread_without_positions_is_an_error(self):
        from django.core.management.base import CommandError

        Spread.objects.get(slug="consulta").positions.all().delete()

        with self.assertRaises(CommandError):
            call_command("check_deck", stdout=StringIO(), stderr=StringIO())

    def test_a_missing_sample_is_an_error(self):
        from django.core.management.base import CommandError

        Spread.objects.filter(is_sample=True).update(is_sample=False)

        with self.assertRaises(CommandError):
            call_command("check_deck", stdout=StringIO(), stderr=StringIO())

    def test_an_active_product_without_a_spread_is_an_error(self):
        from django.core.management.base import CommandError

        agent = Agent.objects.create(
            slug="tarota", name="Tarota", persona_prompt="p", reading_prompt="r"
        )
        Product.objects.create(
            agent=agent, slug="suelto", name="Suelto", questions=1, price="1"
        )
        err = StringIO()

        with self.assertRaises(CommandError):
            call_command("check_deck", stdout=StringIO(), stderr=err)
        self.assertIn("suelto", err.getvalue())

    def test_reading_cards_help_text_names_the_orientation(self):
        help_text = Reading._meta.get_field("cards").help_text

        self.assertIn("reversed", help_text)


class LlmClientTests(TestCase):
    @override_settings(OPENROUTER_API_KEY="test-key", LLM_MODEL="test/model")
    def test_retries_then_raises_llm_error(self):
        with (
            patch(
                "core.services.llm.requests.post",
                side_effect=requests.RequestException("boom"),
            ) as post,
            patch("core.services.llm.time.sleep") as sleep,
        ):
            with self.assertRaises(llm.LlmError):
                llm.complete([{"role": "user", "content": "hola"}])
        self.assertEqual(post.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    @override_settings(OPENROUTER_API_KEY="test-key", LLM_MODEL="test/model")
    def test_reasoning_flag_is_sent(self):
        response = Mock()
        response.json.return_value = {"choices": [{"message": {"content": "ok"}}]}
        with patch("core.services.llm.requests.post", return_value=response) as post:
            llm.complete([{"role": "user", "content": "hola"}], reasoning=True)
            self.assertIs(post.call_args.kwargs["json"]["reasoning"]["enabled"], True)
            llm.complete([{"role": "user", "content": "hola"}], reasoning=False)
            self.assertIs(post.call_args.kwargs["json"]["reasoning"]["enabled"], False)

    @override_settings(OPENROUTER_API_KEY="test-key", LLM_MODEL="test/model")
    def test_empty_content_retries_then_raises(self):
        response = Mock()
        response.json.return_value = {"choices": [{"message": {"content": None}}]}
        with (
            patch("core.services.llm.requests.post", return_value=response) as post,
            patch("core.services.llm.time.sleep") as sleep,
        ):
            with self.assertRaises(llm.LlmError):
                llm.complete([{"role": "user", "content": "hola"}])
        self.assertEqual(post.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    @override_settings(OPENROUTER_API_KEY="test-key", LLM_MODEL="test/model")
    def test_timeout_and_output_cap(self):
        response = Mock()
        response.json.return_value = {"choices": [{"message": {"content": "ok"}}]}
        with patch("core.services.llm.requests.post", return_value=response) as post:
            text = llm.complete([{"role": "user", "content": "hola"}], max_tokens=99_999)
        self.assertEqual(text, "ok")
        self.assertEqual(post.call_args.kwargs["timeout"], llm.TIMEOUT)
        self.assertEqual(post.call_args.kwargs["json"]["max_tokens"], llm.MAX_OUTPUT_TOKENS)


class ReadingCoreTests(TestCase):
    PROMPT = "eres tarotista"

    def cards(self, reversed=False):
        return [
            {
                "id": "mayor-00-loco",
                "name": "El Loco",
                "position": "la situación",
                "reversed": reversed,
            }
        ]

    def test_three_kinds(self):
        for kind in ("questions", "binary", "narrative"):
            verdict = '"veredicto": "si", ' if kind == "binary" else ""
            reply = f'{{{verdict}"burbujas": ["una", "dos"]}}'
            got = reading.read(
                "¿qué hago?",
                self.cards(),
                kind,
                prompt=self.PROMPT,
                complete=lambda messages, reply=reply: reply,
            )
            self.assertEqual(got.bubbles, ["una", "dos"])
            self.assertEqual(bool(got.verdict), kind == "binary")

    def test_history_reaches_the_prompt(self):
        seen = {}

        def fake(messages):
            seen["text"] = messages[-1]["content"]
            return '{"burbujas": ["ok"]}'

        reading.read(
            "¿y después?",
            self.cards(),
            "questions",
            prompt=self.PROMPT,
            history=[
                {
                    "question": "¿qué hago?",
                    "bubbles": ["Primera respuesta.", "Segunda respuesta."],
                }
            ],
            complete=fake,
        )
        self.assertIn("¿qué hago?", seen["text"])
        self.assertIn("Primera respuesta.", seen["text"])
        self.assertIn("Segunda respuesta.", seen["text"])
        self.assertLess(seen["text"].index("¿qué hago?"), seen["text"].index("¿y después?"))

    def test_cards_carry_position_and_orientation(self):
        seen = {}

        def fake(messages):
            seen["text"] = messages[-1]["content"]
            return '{"burbujas": ["ok"]}'

        reading.read(
            "¿qué hago?",
            self.cards(reversed=True),
            "questions",
            prompt=self.PROMPT,
            complete=fake,
        )
        self.assertIn("El Loco", seen["text"])
        self.assertIn("la situación", seen["text"])
        self.assertIn("invertida", seen["text"])

    def test_reasoning_is_off_for_every_kind(self):
        calls = []

        def fake(messages, **kwargs):
            calls.append(kwargs.get("reasoning", False))
            return '{"veredicto": "si", "burbujas": ["ok"]}'

        with patch("core.services.reading.llm.complete", side_effect=fake):
            for kind in ("questions", "binary", "narrative"):
                reading.read("¿sí?", self.cards(), kind, prompt=self.PROMPT)
        self.assertEqual(calls, [False, False, False])

    def test_binary_asks_for_one_part_per_bubble(self):
        seen = {}

        def fake(messages):
            seen["text"] = messages[-1]["content"]
            return '{"veredicto": "si", "burbujas": ["ok"]}'

        reading.read(
            "¿sí?",
            self.cards(),
            "binary",
            prompt=self.PROMPT,
            complete=fake,
        )
        text = seen["text"]
        self.assertIn("una por burbuja", text)
        self.assertIn("2-4 burbujas", text)
        for part in ("veredicto", "carta y porqué", "condición", "acción"):
            self.assertIn(part, text)

    def test_binary_starts_from_the_lean(self):
        seen = {}

        def fake(messages):
            seen["text"] = messages[-1]["content"]
            return '{"veredicto": "no", "burbujas": ["ok"]}'

        reading.read(
            "¿sí?",
            self.cards(reversed=True),
            "binary",
            prompt=self.PROMPT,
            complete=fake,
        )
        text = seen["text"]
        self.assertIn("Tendencia: no", text)
        self.assertIn("parte de la tendencia", text)
        self.assertIn("favorable", text)
        self.assertIn("cuatro partes", text)
        self.assertIn("40-70", text)

    def test_other_person_reads_its_own_text(self):
        cards = [
            {
                "id": "mayor-00-loco",
                "name": "El Loco",
                "position": "La otra persona",
                "reversed": False,
            }
        ]
        seen = {}

        def fake(messages):
            seen["text"] = messages[-1]["content"]
            return '{"burbujas": ["ok"]}'

        reading.read(
            "¿cómo va?",
            cards,
            "narrative",
            prompt=self.PROMPT,
            complete=fake,
        )
        self.assertIn("Llega desde un borde", seen["text"])
        self.assertNotIn("Estás en el borde", seen["text"])
        self.assertIn("tercera persona", seen["text"])

    def test_position_voice_and_lengths(self):
        cards = [
            {
                "id": "mayor-00-loco",
                "name": "El Loco",
                "position": position,
                "reversed": False,
            }
            for position in ("La otra persona", "Hacia dónde va")
        ]
        seen = {}

        def fake(messages):
            seen["text"] = messages[-1]["content"]
            return '{"burbujas": ["ok"]}'

        reading.read(
            "¿cómo va?",
            cards,
            "narrative",
            prompt=self.PROMPT,
            complete=fake,
        )
        self.assertIn("tercera persona", seen["text"])
        self.assertIn("si nada cambia", seen["text"])
        self.assertIn("350-450", seen["text"])
        self.assertIn("5-6", seen["text"])

        seen.clear()
        reading.read(
            "¿qué hago?",
            self.cards(),
            "questions",
            prompt=self.PROMPT,
            complete=fake,
        )
        self.assertIn("80-120", seen["text"])
        self.assertIn("2-3", seen["text"])

    def test_binary_verdict_is_one_of_four(self):
        for verdict in reading.VERDICTS:
            reply = f'{{"veredicto": "{verdict}", "burbujas": ["ok"]}}'
            got = reading.read(
                "¿sí?",
                self.cards(),
                "binary",
                prompt=self.PROMPT,
                complete=lambda messages, reply=reply: reply,
            )
            self.assertEqual(got.verdict, verdict)

        bad = reading.read(
            "¿sí?",
            self.cards(),
            "binary",
            prompt=self.PROMPT,
            complete=lambda messages: '{"veredicto": "quizá", "burbujas": ["ok"]}',
        )
        self.assertEqual(bad.verdict, "")

    def test_broken_json_degrades_to_paragraphs(self):
        got = reading.read(
            "¿qué hago?",
            self.cards(),
            "questions",
            prompt=self.PROMPT,
            complete=lambda messages: "Primera parte.\n\nSegunda parte.",
        )
        self.assertEqual(got.bubbles, ["Primera parte.", "Segunda parte."])

    def test_malformed_json_still_returns_bubbles(self):
        got = reading.read(
            "¿qué hago?",
            self.cards(),
            "questions",
            prompt=self.PROMPT,
            complete=lambda messages: '{"burbujas":["uno","dos"}',
        )
        self.assertEqual(got.bubbles, ["uno", "dos"])

    def test_fenced_json_is_stripped(self):
        for reply in (
            '```json {"burbujas": ["uno", "dos"]} ```',
            '```json\n{"burbujas": ["uno", "dos"]}\n```',
        ):
            got = reading.read(
                "¿qué hago?",
                self.cards(),
                "questions",
                prompt=self.PROMPT,
                complete=lambda messages, reply=reply: reply,
            )
            self.assertEqual(got.bubbles, ["uno", "dos"])


class ReadingPromptTests(TestCase):
    def _agent(self, **overrides):
        values = {
            "slug": "prompt-test",
            "name": "Prompt Test",
            "persona_prompt": "PERSONA",
            "reading_prompt": "LECTURA",
            "model": "test/model",
        }
        values.update(overrides)
        return Agent.objects.create(**values)

    def test_system_prompt_joins_persona_and_reading(self):
        self.assertEqual(
            reading.system_prompt(self._agent()),
            "PERSONA\n\nLECTURA",
        )

    def test_system_prompt_falls_back_when_prompts_are_placeholders(self):
        agent = self._agent(
            persona_prompt="PLACEHOLDER — fase 2 rellena esto.",
            reading_prompt="",
        )
        self.assertEqual(reading.system_prompt(agent), reading.DEFAULT_PROMPT)

    def test_system_prompt_without_agent_uses_default(self):
        self.assertEqual(reading.system_prompt(None), reading.DEFAULT_PROMPT)

    @patch("core.services.llm.complete", return_value='{"burbujas": ["ok"]}')
    def test_read_passes_the_model_to_the_client(self, complete):
        agent = self._agent()
        result = reading.read(
            "¿sí?",
            [],
            "questions",
            prompt=reading.system_prompt(agent),
            model=agent.model,
        )
        self.assertEqual(result.bubbles, ["ok"])
        self.assertEqual(complete.call_args.kwargs["model"], "test/model")

    @patch("core.management.commands.chat.reading.read")
    def test_chat_uses_the_agent_prompt_and_model(self, read):
        read.return_value = reading.Reading(["ok"])
        self._agent()
        with patch("sys.stdin", StringIO("1\n¿qué hago?\n")):
            call_command("chat", fake=True, stdout=StringIO())
        kwargs = read.call_args.kwargs
        self.assertIn("PERSONA", kwargs["prompt"])
        self.assertIn("LECTURA", kwargs["prompt"])
        self.assertEqual(kwargs["model"], "test/model")


class ReadingLabModelTests(TestCase):
    def setUp(self):
        self.spread = Spread.objects.create(
            slug="lab-questions", name="Lab questions", kind="questions"
        )
        self.narrative = Spread.objects.create(
            slug="lab-narrative", name="Lab narrative", kind="narrative"
        )

    def _reading(self, **overrides):
        values = {
            "conversation": None,
            "spread": self.spread,
            "question_index": 1,
            "question": "¿qué hago?",
            "cards": [],
            "bubbles": ["ok"],
        }
        values.update(overrides)
        return Reading.objects.create(**values)

    def test_reading_can_have_no_conversation(self):
        reading = self._reading()
        self.assertIsNone(reading.conversation_id)
        self.assertEqual(str(reading), "Laboratorio · pregunta 1")

    def test_reading_records_its_spread(self):
        self.assertEqual(self._reading().spread, self.spread)

    def test_narrative_lab_reading_is_not_a_sample(self):
        reading = self._reading(spread=self.narrative, question_index=0, question="")
        self.assertEqual(str(reading), "Laboratorio · lectura narrativa")

    def test_deleting_a_spread_keeps_the_reading(self):
        reading = self._reading()
        self.spread.delete()
        reading.refresh_from_db()
        self.assertIsNone(reading.spread_id)

    def test_admin_origin_is_lab_without_conversation(self):
        from django.contrib import admin

        from core.admin import ReadingAdmin

        reading = self._reading()
        self.assertEqual(ReadingAdmin(Reading, admin.site).origin(reading), "Laboratorio")


class CardImageTests(TestCase):
    CARDS = Path(__file__).resolve().parent.parent / "static" / "cards"

    def test_every_active_card_has_an_image(self):
        active = list(DeckCard.objects.filter(active=True))
        self.assertEqual(len(active), TOTAL_CARDS)
        for card in active:
            path = self.CARDS / f"{card.slug}.webp"
            self.assertTrue(path.exists(), card.slug)
            self.assertGreater(path.stat().st_size, 0, card.slug)
            header = path.read_bytes()[:12]
            self.assertEqual(header[:4], b"RIFF", card.slug)
            self.assertEqual(header[8:12], b"WEBP", card.slug)

    def test_the_deck_has_exactly_the_active_cards(self):
        files = {path.stem for path in self.CARDS.glob("*.webp")}
        expected = set(
            DeckCard.objects.filter(active=True).values_list("slug", flat=True)
        )
        self.assertEqual(files, expected)

    def test_sources_name_the_license(self):
        text = (self.CARDS / "SOURCES.md").read_text(encoding="utf-8")
        for needle in ("Lequart", "1890", "Public domain", "Wikimedia Commons"):
            self.assertIn(needle, text)


class ReadingLabViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser("lab", "lab@example.com", "pw")
        self.client.force_login(self.user)

    def test_lab_needs_staff(self):
        self.client.logout()
        response = self.client.get(reverse("admin:core_lab"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])

    def test_lab_lists_the_services(self):
        response = self.client.get(reverse("admin:core_lab"))
        self.assertEqual(response.status_code, 200)
        for name in (
            "Muestra",
            "Sí o no",
            "Consulta",
            "Consulta larga",
            "Lectura de amor",
        ):
            self.assertContains(response, name)
        self.assertContains(response, "Laboratorio")

    def test_lab_has_service_tabs(self):
        response = self.client.get(reverse("admin:core_lab"))
        self.assertNotContains(response, "<select")
        self.assertContains(response, "lab-service-tab")
        self.assertContains(response, 'aria-current="page"')
        for slug in ("muestra", "sino", "consulta", "larga", "amor"):
            self.assertContains(response, f'href="?spread={slug}"')

    def test_draw_stores_cards_in_the_session(self):
        response = self.client.post(
            reverse("admin:core_lab"),
            {"action": "draw", "spread": "muestra", "question_1": "¿qué hago?"},
        )
        self.assertEqual(response.status_code, 200)
        cards = self.client.session["lab_cards"]
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]["position"], "la situación")
        self.assertEqual(cards[0]["question_index"], 1)
        self.assertContains(response, "/static/cards/")
        self.assertContains(response, cards[0]["name"])

    def test_draw_needs_the_questions(self):
        response = self.client.post(
            reverse("admin:core_lab"),
            {
                "action": "draw",
                "spread": "consulta",
                "question_1": "",
                "question_2": "",
                "question_3": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("lab_cards", self.client.session)
        self.assertContains(response, "Escribe las preguntas")

    def test_consulta_draws_a_time_group_and_one_card_per_question(self):
        response = self.client.post(
            reverse("admin:core_lab"),
            {
                "action": "draw",
                "spread": "consulta",
                "question_1": "a",
                "question_2": "b",
                "question_3": "c",
            },
        )
        cards = self.client.session["lab_cards"]
        self.assertEqual(len(cards), 6)
        self.assertEqual(
            [card["question_index"] for card in cards],
            [0, 0, 0, 1, 2, 3],
        )
        self.assertContains(response, "Pasado, presente y futuro")
        self.assertContains(response, "Pregunta 1: a")

    def test_narrative_draws_six_cards(self):
        response = self.client.post(
            reverse("admin:core_lab"),
            {"action": "draw", "spread": "amor", "situation": "estamos distantes"},
        )
        cards = self.client.session["lab_cards"]
        self.assertEqual(len(cards), 6)
        self.assertEqual({card["question_index"] for card in cards}, {0})
        self.assertContains(response, "Lectura de amor")

    def test_sidebar_has_the_lab_link(self):
        response = self.client.get(reverse("admin:index"))
        self.assertContains(response, reverse("admin:core_lab"))


class ReadingLabChatTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(
            "labchat", "labchat@example.com", "pw"
        )
        self.client.force_login(self.user)
        self.agent = Agent.objects.create(
            slug="lab-agent",
            name="Lab Agent",
            persona_prompt="PERSONA",
            reading_prompt="LECTURA",
            model="test/model",
        )

    def _draw(self, spread, **questions):
        return self.client.post(
            reverse("admin:core_lab"),
            {"action": "draw", "spread": spread, **questions},
        )

    def _read(self, spread):
        return self.client.post(
            reverse("admin:core_lab"), {"action": "read", "spread": spread}
        )

    @patch("core.lab.reading.read")
    def test_read_saves_the_time_block_and_each_question(self, read):
        histories = []

        def fake_read(*args, **kwargs):
            histories.append(list(kwargs["history"]))
            return reading.Reading(["b1", "b2"])

        read.side_effect = fake_read
        self._draw(
            "consulta", question_1="a", question_2="b", question_3="c"
        )
        response = self._read("consulta")
        self.assertEqual(response.status_code, 200)
        rows = list(Reading.objects.order_by("question_index"))
        self.assertEqual([row.question_index for row in rows], [0, 1, 2, 3])
        self.assertEqual(
            [row.question for row in rows],
            [reading.TIME_QUESTION, "a", "b", "c"],
        )
        self.assertEqual([len(row.cards) for row in rows], [3, 1, 1, 1])
        self.assertTrue(all(row.spread.slug == "consulta" for row in rows))
        self.assertTrue(all(row.conversation_id is None for row in rows))
        self.assertTrue(all(row.bubbles == ["b1", "b2"] for row in rows))
        self.assertEqual(read.call_count, 4)
        self.assertEqual(read.call_args_list[0].args[0], reading.TIME_QUESTION)
        self.assertEqual([len(history) for history in histories], [0, 1, 2, 3])
        self.assertEqual(histories[1][0]["question"], reading.TIME_QUESTION)

    @patch("core.lab.reading.read")
    def test_read_keeps_the_chat_in_the_session(self, read):
        read.return_value = reading.Reading(["b1", "b2"])
        self._draw("muestra", question_1="a")
        response = self._read("muestra")
        self.assertEqual(len(self.client.session["lab_chat"]), 1)
        self.assertContains(response, "b1")

    @patch("core.lab.reading.read")
    def test_read_uses_the_agent_prompt_and_model(self, read):
        read.return_value = reading.Reading(["b1"])
        self._draw("muestra", question_1="a")
        self._read("muestra")
        kwargs = read.call_args.kwargs
        self.assertIn("PERSONA", kwargs["prompt"])
        self.assertIn("LECTURA", kwargs["prompt"])
        self.assertEqual(kwargs["model"], "test/model")

    @patch("core.lab.reading.read")
    def test_read_narrative_uses_the_situation(self, read):
        read.return_value = reading.Reading(["b1"])
        self._draw("amor", situation="estamos distantes")
        self._read("amor")
        row = Reading.objects.get()
        self.assertEqual(row.question_index, 0)
        self.assertEqual(row.question, "estamos distantes")
        self.assertEqual(len(row.cards), 6)

    def test_read_without_a_draw_is_an_error(self):
        response = self._read("muestra")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Tira las cartas primero")
        self.assertEqual(Reading.objects.count(), 0)

    @patch("core.lab.reading.read")
    def test_read_without_an_agent_is_an_error(self, read):
        self._draw("muestra", question_1="a")
        Agent.objects.all().delete()
        response = self._read("muestra")
        self.assertContains(response, "No hay un agente activo")
        self.assertEqual(Reading.objects.count(), 0)
        read.assert_not_called()

    @patch("core.lab.reading.read", side_effect=llm.LlmError("boom"))
    def test_read_failure_saves_nothing(self, read):
        self._draw(
            "consulta", question_1="a", question_2="b", question_3="c"
        )
        response = self._read("consulta")
        self.assertContains(response, "El modelo no respondió")
        self.assertEqual(Reading.objects.count(), 0)


class ReadingLabDetailsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(
            "labdetails", "labdetails@example.com", "pw"
        )
        self.client.force_login(self.user)
        self.agent = Agent.objects.create(
            slug="lab-details",
            name="Lab Details",
            persona_prompt="PERSONA",
            reading_prompt="LECTURA",
            model="test/model",
        )

    def _draw(self, spread="muestra", **questions):
        return self.client.post(
            reverse("admin:core_lab"),
            {"action": "draw", "spread": spread, **questions},
        )

    def _read(self, spread="muestra", **extra):
        return self.client.post(
            reverse("admin:core_lab"),
            {"action": "read", "spread": spread, **extra},
        )

    @patch("core.services.llm.complete", return_value='{"burbujas": ["b1"]}')
    def test_details_show_prompt_model_and_raw(self, complete):
        self._draw("muestra", question_1="a")
        response = self._read("muestra")
        self.assertContains(response, "b1")
        self.assertContains(response, "test/model")
        self.assertContains(response, "Prompt exacto")
        self.assertContains(response, "PERSONA")
        self.assertContains(response, "{&quot;burbujas&quot;: [&quot;b1&quot;]}")

    @patch("core.services.llm.complete", return_value='{"burbujas": ["b1"]}')
    def test_trace_is_stored_in_the_session(self, complete):
        self._draw("muestra", question_1="a")
        self._read("muestra")
        trace = self.client.session["lab_chat"][0]["trace"]
        self.assertIn("PERSONA", trace["messages"][0]["content"])
        self.assertEqual(trace["raw"], '{"burbujas": ["b1"]}')
        self.assertEqual(trace["model"], "test/model")
        self.assertFalse(trace["fake"])

    @patch("core.services.llm.complete", return_value='{"burbujas": ["b1"]}')
    def test_read_fills_the_trace(self, complete):
        trace = {}
        reading.read("q", [], "questions", prompt="P", model="m", trace=trace)
        self.assertEqual(trace["messages"][0]["content"], "P")
        self.assertEqual(trace["raw"], '{"burbujas": ["b1"]}')
        self.assertEqual(trace["model"], "m")

    @patch("core.services.llm.complete")
    def test_no_cost_mode_does_not_call_the_model_or_save(self, complete):
        self._draw("muestra", question_1="a")
        response = self._read("muestra", fake="on")
        complete.assert_not_called()
        self.assertContains(response, "Simulación sin coste")
        trace = self.client.session["lab_chat"][0]["trace"]
        self.assertTrue(trace["fake"])
        self.assertEqual(Reading.objects.count(), 0)


class CardPreviewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(
            "preview", "preview@example.com", "pw"
        )
        self.client.force_login(self.user)
        self.card = DeckCard.objects.get(slug="mayor-00-loco")
        agent = Agent.objects.create(
            slug="preview-agent",
            name="Preview",
            persona_prompt="p",
            reading_prompt="r",
        )
        self.conversation = Conversation.objects.create(
            agent=agent, phone="5215512345678"
        )
        self.reading = Reading.objects.create(
            conversation=self.conversation,
            cards=[
                {
                    "id": "mayor-00-loco",
                    "name": "El Loco",
                    "position": "la situación",
                    "reversed": True,
                }
            ],
            bubbles=["ok"],
        )

    def test_deckcard_list_shows_the_thumbnail(self):
        response = self.client.get(reverse("admin:core_deckcard_changelist"))
        self.assertContains(response, "/static/cards/mayor-00-loco.webp")

    def test_deckcard_change_shows_the_preview(self):
        response = self.client.get(
            reverse("admin:core_deckcard_change", args=[self.card.pk])
        )
        self.assertContains(response, "/static/cards/mayor-00-loco.webp")

    def test_reading_change_shows_the_drawn_cards(self):
        response = self.client.get(
            reverse("admin:core_reading_change", args=[self.reading.pk])
        )
        self.assertContains(response, "/static/cards/mayor-00-loco.webp")
        self.assertContains(response, "invertida")

    def test_conversation_inline_shows_the_drawn_cards(self):
        response = self.client.get(
            reverse("admin:core_conversation_change", args=[self.conversation.pk])
        )
        self.assertContains(response, "/static/cards/mayor-00-loco.webp")

    def test_reading_without_cards_shows_a_dash(self):
        reading = Reading.objects.create(
            conversation=self.conversation, cards=[], bubbles=[]
        )
        response = self.client.get(
            reverse("admin:core_reading_change", args=[reading.pk])
        )
        self.assertContains(response, "—")


class SpreadPositionAdminTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(
            "positions", "positions@example.com", "pw"
        )
        self.client.force_login(self.user)
        self.spread = Spread.objects.get(slug="muestra")

    def test_positions_are_in_the_sidebar(self):
        response = self.client.get(reverse("admin:index"))
        self.assertContains(
            response, reverse("admin:core_spreadposition_changelist")
        )

    def test_positions_list_links_to_the_spread(self):
        response = self.client.get(
            reverse("admin:core_spreadposition_changelist")
        )
        self.assertContains(response, "la situación")
        self.assertContains(
            response,
            reverse("admin:core_spread_change", args=[self.spread.pk]),
        )

    def test_positions_list_is_read_only(self):
        response = self.client.get(
            reverse("admin:core_spreadposition_changelist")
        )
        self.assertNotContains(
            response, reverse("admin:core_spreadposition_add")
        )

    def test_spread_change_shows_the_layout(self):
        response = self.client.get(
            reverse("admin:core_spread_change", args=[self.spread.pk])
        )
        self.assertContains(response, "Layout")
        self.assertContains(response, "Posiciones")
        self.assertContains(response, "la situación")

    def test_inline_is_editable(self):
        response = self.client.get(
            reverse("admin:core_spread_change", args=[self.spread.pk])
        )
        self.assertContains(response, "positions-0-label")

    def test_spread_change_shows_the_last_reading_cards(self):
        Reading.objects.create(
            spread=self.spread,
            question="¿Me quiere?",
            cards=[
                {
                    "id": "mayor-00-loco",
                    "name": "El Loco",
                    "position": "la situación",
                    "reversed": False,
                }
            ],
            bubbles=["ok"],
        )
        response = self.client.get(
            reverse("admin:core_spread_change", args=[self.spread.pk])
        )
        self.assertContains(response, "Última lectura")
        self.assertContains(response, "¿Me quiere?")
        self.assertContains(response, "/static/cards/mayor-00-loco.webp")

    def test_spread_change_without_readings_says_so(self):
        response = self.client.get(
            reverse("admin:core_spread_change", args=[self.spread.pk])
        )
        self.assertContains(response, "Sin lecturas todavía.")

    def test_spread_list_shows_the_last_reading_cards(self):
        Reading.objects.create(
            spread=self.spread,
            cards=[{"id": "mayor-00-loco", "name": "El Loco", "position": "la situación"}],
            bubbles=["ok"],
        )
        response = self.client.get(reverse("admin:core_spread_changelist"))
        self.assertContains(response, "/static/cards/mayor-00-loco.webp")

    def test_reading_list_shows_the_cards(self):
        Reading.objects.create(
            spread=self.spread,
            cards=[{"id": "mayor-00-loco", "name": "El Loco", "position": "la situación"}],
            bubbles=["ok"],
        )
        response = self.client.get(reverse("admin:core_reading_changelist"))
        self.assertContains(response, "/static/cards/mayor-00-loco.webp")

    def test_inlines_use_unfold(self):
        from unfold.admin import StackedInline, TabularInline

        from core.admin import AgentVersionInline, ReadingInline, SpreadPositionInline

        self.assertTrue(issubclass(SpreadPositionInline, TabularInline))
        self.assertTrue(issubclass(ReadingInline, TabularInline))
        self.assertTrue(issubclass(AgentVersionInline, StackedInline))


class AgentSeedTests(TestCase):
    def test_seed_creates_alexa_with_both_prompts(self):
        call_command("seed_agent")
        agent = Agent.objects.get(slug="alexa")
        self.assertEqual(agent.name, "Alexa")
        self.assertEqual(agent.persona_prompt, reading.DEFAULT_PROMPT)
        self.assertTrue(agent.reading_prompt)
        self.assertNotIn("PLACEHOLDER", agent.reading_prompt)
        self.assertTrue(agent.active)

    def test_seed_renames_the_existing_agent(self):
        Agent.objects.create(
            slug="tarota",
            name="Tarota",
            persona_prompt="p",
            reading_prompt="r",
        )
        call_command("seed_agent")
        self.assertEqual(Agent.objects.count(), 1)
        agent = Agent.objects.get()
        self.assertEqual(agent.slug, "alexa")
        self.assertEqual(agent.name, "Alexa")

    def test_seed_is_idempotent(self):
        call_command("seed_agent")
        call_command("seed_agent")
        self.assertEqual(Agent.objects.filter(slug="alexa").count(), 1)


class ChatCommandTests(TestCase):
    def test_menu_has_five_services(self):
        out = StringIO()
        with patch("sys.stdin", StringIO("")):
            call_command("chat", fake=True, stdout=out)
        text = out.getvalue()
        for name in (
            "Muestra",
            "Sí o no",
            "Consulta",
            "Consulta larga",
            "Lectura de amor",
        ):
            self.assertIn(name, text)

    def test_consulta_asks_three_questions_with_six_cards(self):
        out = StringIO()
        with patch("sys.stdin", StringIO("3\nprimera\nsegunda\ntercera\n")):
            call_command("chat", fake=True, stdout=out)
        text = out.getvalue()
        self.assertEqual(text.count("Cartas: 3"), 1)
        self.assertEqual(text.count("Cartas: 1"), 3)
        self.assertEqual(len(re.findall(r"Cartas: \d+", text)), 4)

    def test_each_service_runs_its_flow(self):
        questions = {
            "1": "¿qué hago?\n",
            "2": "q1\nq2\nq3\n",
            "3": "q1\nq2\nq3\n",
            "4": "q1\nq2\nq3\nq4\nq5\n",
            "5": "",
        }
        expected = {"1": (1, 1), "2": (3, 3), "3": (4, 6), "4": (6, 8), "5": (1, 6)}
        for choice, (readings, cards) in expected.items():
            out = StringIO()
            with patch("sys.stdin", StringIO(choice + "\n" + questions[choice])):
                call_command("chat", fake=True, stdout=out)
            text = out.getvalue()
            self.assertEqual(len(re.findall(r"Cartas: \d+", text)), readings)
            self.assertEqual(
                sum(int(n) for n in re.findall(r"Cartas: (\d+)", text)), cards
            )

    def test_session_never_repeats_a_card(self):
        out = StringIO()
        with (
            patch("core.services.deck.random.SystemRandom", return_value=random.Random(10)),
            patch("sys.stdin", StringIO("4\nq1\nq2\nq3\nq4\nq5\n")),
        ):
            call_command("chat", fake=True, stdout=out)
        ids = []
        for line in out.getvalue().splitlines():
            if "|" in line:
                ids += line.split("|", 1)[1].split()
        self.assertEqual(len(ids), 8)
        self.assertEqual(len(ids), len(set(ids)))

    def test_llm_error_prints_a_human_line(self):
        out = StringIO()
        with (
            patch("sys.stdin", StringIO("1\n¿qué hago?\n")),
            patch(
                "core.management.commands.chat.reading.read",
                side_effect=llm.LlmError("boom"),
            ),
        ):
            call_command("chat", fake=True, stdout=out)
        self.assertIn(
            "El modelo no respondió; intenta de nuevo en un momento.",
            out.getvalue(),
        )

    def test_chat_menu_then_reads_stdin_line_by_line(self):
        out = StringIO()
        with patch("sys.stdin", StringIO("2\n¿sí?\n¿no?\n")):
            call_command("chat", fake=True, stdout=out)
        text = out.getvalue()
        self.assertEqual(len(re.findall(r"Cartas: 1", text)), 2)

    def test_eof_exits(self):
        out = StringIO()
        with patch("sys.stdin", StringIO("")):
            call_command("chat", fake=True, stdout=out)
        self.assertIn("Lectura de amor", out.getvalue())
