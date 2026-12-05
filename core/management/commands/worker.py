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

logger = logging.getLogger(__name__)

# A worker killed mid-job leaves the row RUNNING; after this lease another
# worker may reclaim it. Jobs are short (one send), so 10 minutes is generous.
LEASE = timedelta(minutes=10)
MAX_ATTEMPTS = 5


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
                try:
                    job = self._claim()
                    if job is None:
                        time.sleep(1)
                        continue
                    self._run(job)
                except Exception:  # noqa: BLE001 — one bad job must not kill the loop
                    logger.exception("worker loop error")
                    time.sleep(1)
        except KeyboardInterrupt:
            self.stdout.write("worker stopped")

    def _claim(self):
        now = timezone.now()
        # Reaper: recover jobs whose worker died mid-send.
        Job.objects.filter(
            status=Job.Status.RUNNING, started_at__lt=now - LEASE
        ).update(status=Job.Status.PENDING, started_at=None, run_at=now)

        qs = Job.objects.filter(
            status=Job.Status.PENDING, run_at__lte=now
        ).order_by("run_at", "id")
        with transaction.atomic():
            if connection.features.has_select_for_update:
                qs = qs.select_for_update(skip_locked=True)
            job = qs.first()
            if job is None:
                return None
            job.status = Job.Status.RUNNING
            job.started_at = now
            job.save(update_fields=["status", "started_at"])
            return job

    def _run(self, job):
        try:
            self._dispatch(job)
        except Exception as exc:  # noqa: BLE001 — the job records its own failure
            job.attempts += 1
            job.last_error = f"{type(exc).__name__}: {exc}"
            if job.attempts >= MAX_ATTEMPTS:
                job.status = Job.Status.FAILED
            else:
                job.status = Job.Status.PENDING
                job.run_at = timezone.now() + timedelta(seconds=30 * 2**job.attempts)
            logger.exception("job %s failed", job.pk)
        finally:
            self._persist(job)

    def _persist(self, job):
        """Write the outcome without ever colliding with the pending index.

        A retry can find a newer burst already owning the pending slot; in that
        case the sibling keeps the work and this job finishes.
        """
        if job.status == Job.Status.PENDING and job.conversation_id is not None:
            sibling = (
                Job.objects.filter(
                    conversation_id=job.conversation_id,
                    kind=job.kind,
                    status=Job.Status.PENDING,
                )
                .exclude(pk=job.pk)
                .first()
            )
            if sibling is not None:
                if job.run_at > sibling.run_at:
                    sibling.run_at = job.run_at
                    sibling.save(update_fields=["run_at"])
                job.status = Job.Status.DONE

        job.started_at = None
        Job.objects.filter(pk=job.pk).update(
            status=job.status,
            attempts=job.attempts,
            last_error=job.last_error,
            run_at=job.run_at,
            started_at=None,
        )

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

        text = "recibido"  # phase 1: fixed reply
        enviar(conversation.phone, text)
        Message.objects.create(
            conversation=conversation,
            wa_id=f"out-{uuid.uuid4()}",
            direction=Message.Direction.OUT,
            body=text,
        )
        job.status = Job.Status.DONE
