import json
import logging

from django.conf import settings
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from core.models import Agent, Conversation, Message
from core.services import gowa
from core.services.queue import enqueue_respond, next_run_at

logger = logging.getLogger(__name__)


@csrf_exempt
@require_POST
def gowa_webhook(request):
    """GoWA -> Django. Store the message, enqueue one `respond`, answer fast."""
    if not settings.GOWA_WEBHOOK_SECRET:
        if not settings.DEBUG:
            return JsonResponse({"error": "webhook secret not configured"}, status=503)
    elif not constant_time_compare(
        request.headers.get("X-Webhook-Secret", ""), settings.GOWA_WEBHOOK_SECRET
    ):
        return JsonResponse({"error": "forbidden"}, status=403)

    try:
        payload = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "invalid json"}, status=400)

    agent = Agent.objects.filter(active=True).order_by("id").first()
    if agent is None:
        logger.error("GoWA webhook ignored: no active agent")
        return JsonResponse({"status": "ignored", "reason": "no active agent"})

    accepted = 0
    for inbound in gowa.parsear(payload):
        if inbound.from_me:
            continue

        now = timezone.now()
        conversation, created = Conversation.objects.get_or_create(
            agent=agent,
            phone=inbound.phone,
            defaults={
                "last_inbound_at": now,
                "state": Conversation.State.NEW,
                "name": inbound.from_name,
            },
        )
        if not created:
            conversation.last_inbound_at = now
            fields = ["last_inbound_at"]
            if inbound.from_name and not conversation.name:
                conversation.name = inbound.from_name
                fields.append("name")
            conversation.save(update_fields=fields)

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
            continue  # GoWA retried the webhook

        enqueue_respond(conversation, next_run_at(agent, conversation.last_inbound_at))
        accepted += 1

    return JsonResponse({"status": "ok", "accepted": accepted})
