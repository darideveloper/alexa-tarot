import json
import logging

from django.conf import settings
from django.http import JsonResponse
from django.utils.crypto import constant_time_compare
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from core.channels.inbound import handle_inbound

logger = logging.getLogger(__name__)


@csrf_exempt
@require_POST
def gowa_webhook(request):
    """GoWA -> Django. Validate the secret, delegate, answer fast."""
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

    accepted = handle_inbound(payload)
    if accepted is None:
        logger.error("GoWA webhook ignored: no active agent")
        return JsonResponse({"status": "ignored", "reason": "no active agent"})
    return JsonResponse({"status": "ok", "accepted": accepted})
