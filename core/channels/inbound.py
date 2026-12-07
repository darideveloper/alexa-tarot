"""Inbound pipeline: one channel-neutral door for every message.

The webhook validates the transport secret; this module owns the business
reaction (conversation, rate limit, message log, queue) so a second channel
only has to parse and call `handle_inbound`.
"""

import logging
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from core.models import Agent, Conversation, Message
from core.channels import gowa
from core.services.queue import enqueue_respond, next_run_at

logger = logging.getLogger(__name__)

# plan §18: 30 messages/hour per phone; above that the message is ignored and
# the conversation is flagged for review.
RATE_LIMIT_PER_HOUR = 30


def handle_inbound(payload):
    """Store inbound messages and enqueue one reply.

    Returns the number accepted, or None when there is no active agent.
    """
    agent = Agent.objects.filter(active=True).order_by("id").first()
    if agent is None:
        return None

    accepted = 0
    for inbound in gowa.parsear(payload):
        if inbound.from_me:
            continue

        now = timezone.now()
        conversation, _ = Conversation.objects.get_or_create(
            agent=agent,
            phone=inbound.phone,
            defaults={
                "last_inbound_at": now,
                "state": Conversation.State.NEW,
                "name": inbound.from_name,
            },
        )

        last_hour = now - timedelta(hours=1)
        recent = Message.objects.filter(
            conversation=conversation,
            direction=Message.Direction.IN,
            created_at__gte=last_hour,
        ).count()
        if recent >= RATE_LIMIT_PER_HOUR:
            if not conversation.needs_review:
                conversation.needs_review = True
                conversation.save(update_fields=["needs_review"])
            logger.warning("rate limit hit for %s; message ignored", conversation.phone)
            continue

        try:
            with transaction.atomic():
                Message.objects.create(
                    conversation=conversation,
                    wa_id=inbound.wa_id,
                    direction=Message.Direction.IN,
                    body=inbound.body,
                    raw=inbound.raw,
                )
        except IntegrityError:
            continue  # GoWA retried the webhook: do not touch timestamps

        conversation.last_inbound_at = now
        fields = ["last_inbound_at"]
        if inbound.from_name and not conversation.name:
            conversation.name = inbound.from_name
            fields.append("name")
        conversation.save(update_fields=fields)

        enqueue_respond(conversation, next_run_at(agent, conversation.last_inbound_at))
        accepted += 1

    return accepted
