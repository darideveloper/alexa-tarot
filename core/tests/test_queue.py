from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from core.models import Agent, Conversation, Job, Message
from core.models import Deck
from core.channels import gowa
from core.services.queue import next_run_at

class WorkerTests(TestCase):
    def setUp(self):
        self.agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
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


class ScheduleTests(TestCase):
    def setUp(self):
        self.agent = Agent.objects.create(deck=Deck.objects.get(slug="marsella"), 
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


