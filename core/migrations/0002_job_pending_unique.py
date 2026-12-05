"""Debounce index: one pending job per (conversation, kind).

Enqueueing is INSERT ... ON CONFLICT DO UPDATE semantically (see
core/services/queue.py): three messages in a burst collapse into one job.
"""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            CREATE UNIQUE INDEX one_pending_per_kind
            ON core_job (conversation_id, kind)
            WHERE status = 'pending';
            """,
            reverse_sql="DROP INDEX IF EXISTS one_pending_per_kind;",
        ),
    ]
