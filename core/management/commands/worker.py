"""Postgres-backed worker: `python manage.py worker`.

One process, one job at a time: two messages of the same conversation are never
processed concurrently (plan §9). Uses FOR UPDATE SKIP LOCKED when the backend
supports it; SQLite (tests) falls back to a plain claim.
"""

import logging
import time
import uuid
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import connection, transaction
from django.utils import timezone

from core.models import Job, Message
from core.services.gowa import enviar
from core.services.queue import next_run_at

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Procesa trabajos pendientes de la tabla jobs (un job a la vez)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--once",
            action="store_true",
            help="Procesa como mucho un trabajo y termina (pruebas y depuración).",
        )

    def handle(self, *args, **options):
        if options["once"]:
            job = self._claim()
            if job is not None:
                self._run(job)
            return

        self.stdout.write("worker started")
        try:
            while True:
                job = self._claim()
                if job is None:
                    time.sleep(1)
                    continue
                self._run(job)
        except KeyboardInterrupt:
            self.stdout.write("worker stopped")

    def _claim(self):
        qs = Job.objects.filter(
            status=Job.Status.PENDING, run_at__lte=timezone.now()
        ).order_by("run_at", "id")
        with transaction.atomic():
            if connection.features.has_select_for_update:
                qs = qs.select_for_update(skip_locked=True)
            job = qs.first()
            if job is None:
                return None
            job.status = Job.Status.RUNNING
            job.save(update_fields=["status"])
            return job

    def _run(self, job):
        try:
            self._dispatch(job)
        except Exception as exc:  # noqa: BLE001 — the job records its own failure
            job.attempts += 1
            job.last_error = f"{type(exc).__name__}: {exc}"
            if job.attempts >= 5:
                job.status = Job.Status.FAILED
            else:
                job.status = Job.Status.PENDING
                job.run_at = timezone.now() + timedelta(seconds=30 * 2**job.attempts)
            logger.exception("job %s failed", job.pk)
        finally:
            job.save()

    def _dispatch(self, job):
        if job.kind == Job.Kind.RESPOND:
            self._respond(job)
        else:
            # deliver / summarize arrive with phases 3 and 2.
            self.stdout.write(f"{job.kind} no implementado todavía; se marca terminado")
            job.status = Job.Status.DONE

    def _respond(self, job):
        conversation = job.conversation
        if conversation is None or conversation.human_mode:
            job.status = Job.Status.DONE
            return

        # Second safety net: a newer inbound message re-schedules the burst.
        if conversation.last_inbound_at > job.created_at + timedelta(seconds=1):
            job.run_at = next_run_at(conversation.agent, conversation.last_inbound_at)
            job.status = Job.Status.PENDING
            return

        text = "recibido"  # phase 1: fixed reply
        enviar(conversation.phone, text)
        Message.objects.create(
            conversation=conversation,
            wa_id=f"out-{uuid.uuid4()}",
            direction=Message.Direction.OUT,
            body=text,
        )
        job.status = Job.Status.DONE
