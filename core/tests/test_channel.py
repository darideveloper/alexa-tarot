import json
from datetime import timedelta
from unittest.mock import patch
import requests
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from core.models import Agent, Conversation, Job, Message
from core.models import Deck
from core.channels import gowa

from core.tests.helpers import PAYLOAD, SECRET, payload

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
        self.agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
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


class GowaSendTests(TestCase):
    @override_settings(GOWA_BASE_URL="")
    @patch("core.channels.gowa.requests.post")
    def test_empty_base_url_is_dry_run(self, post):
        self.assertIsNone(gowa.enviar("5215512345678", "hola"))
        post.assert_not_called()

    @override_settings(GOWA_BASE_URL="http://gowa:3000")
    @patch("core.channels.gowa.requests.post")
    def test_posts_and_returns_message_id(self, post):
        post.return_value.content = b'{"id": "m1"}'
        post.return_value.json.return_value = {"id": "m1"}

        self.assertEqual(gowa.enviar("5215512345678", "hola"), "m1")
        post.assert_called_once()
        self.assertEqual(post.call_args.kwargs["json"], {"phone": "5215512345678", "message": "hola"})

    @override_settings(GOWA_BASE_URL="http://gowa:3000")
    @patch("core.channels.gowa.requests.post")
    def test_non_json_response_is_not_an_error(self, post):
        post.return_value.content = b"ok"
        post.return_value.json.side_effect = ValueError("no json")

        self.assertIsNone(gowa.enviar("5215512345678", "hola"))

    @override_settings(GOWA_BASE_URL="http://gowa:3000")
    @patch("core.channels.gowa.requests.post")
    def test_request_error_becomes_gowa_error(self, post):
        import requests

        post.side_effect = requests.ConnectionError("boom")

        with self.assertRaises(gowa.GowaError):
            gowa.enviar("5215512345678", "hola")


