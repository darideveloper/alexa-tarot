"""GoWA channel adapter.

The webhook and the send call are the only places that know GoWA's shape.
When Cloud API arrives, write `CloudApiChannel` with the same two methods and
nothing else changes (docs/plan-arquitectura.md §16).

Payload shapes accepted (tolerant on purpose, the raw JSON is stored):
    {"event": "message", "payload": {"id": ..., "chat_id": ..., "body": ..., "from_me": ...}}
    {"id": ..., "from": ..., "body": ...}
WhatsApp Baileys-style keys (`key.id`, `key.remoteJid`, `key.fromMe`) also work.
"""

import logging
from dataclasses import dataclass

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class GowaError(Exception):
    pass


@dataclass(frozen=True)
class Inbound:
    wa_id: str
    phone: str
    body: str
    from_me: bool
    from_name: str
    raw: dict


def _first(mapping, *keys):
    for key in keys:
        value = mapping.get(key)
        if value:
            return value
    return None


def _phone(raw_chat: str) -> str:
    """+52155...@s.whatsapp.net:12 -> 52155... (E.164 digits, no '+')."""
    value = str(raw_chat or "").split("@")[0].split(":")[0]
    return "".join(ch for ch in value if ch.isdigit())[:20]


def _as_bool(value) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "si", "sí")
    return bool(value)


def parsear(payload: dict) -> list[Inbound]:
    if not isinstance(payload, dict):
        return []

    event = payload.get("event")
    if event and event not in ("message", "messages"):
        return []

    node = payload.get("payload") if isinstance(payload.get("payload"), dict) else payload
    key = node.get("key") if isinstance(node.get("key"), dict) else {}
    message = node.get("message") if isinstance(node.get("message"), dict) else {}

    chat = _first(node, "chat_id", "from", "remoteJid") or key.get("remoteJid")
    if not chat or str(chat).endswith(("@g.us", "@newsletter", "@broadcast")):
        return []  # grupos y canales: fuera de v1

    extended = message.get("extendedTextMessage")
    body = (
        _first(node, "body", "text", "caption")
        or message.get("conversation")
        or (extended.get("text") if isinstance(extended, dict) else None)
    )
    wa_id = _first(node, "id") or key.get("id") or (message.get("key") or {}).get("id")
    if not wa_id or not body:
        return []  # audio, imagen o evento sin texto

    phone = _phone(chat)
    if not phone:
        return []

    return [
        Inbound(
            wa_id=str(wa_id),
            phone=phone,
            body=str(body),
            from_me=_as_bool(_first(node, "from_me", "is_from_me") or key.get("fromMe")),
            from_name=str(_first(node, "from_name", "pushName") or "")[:80],
            raw=payload,
        )
    ]


def enviar(phone: str, texto: str) -> str | None:
    """POST to GoWA. Empty GOWA_BASE_URL = dry run (dev logs the message)."""
    if not settings.GOWA_BASE_URL:
        logger.info("GOWA dry run -> %s: %s", phone, texto)
        return None

    auth = (settings.GOWA_USER, settings.GOWA_PASSWORD) if settings.GOWA_USER else None
    try:
        response = requests.post(
            f"{settings.GOWA_BASE_URL}/send/message",
            json={"phone": phone, "message": texto},
            auth=auth,
            timeout=15,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise GowaError(f"GoWA send failed for {phone}: {exc}") from exc

    # The message is already sent at this point: a non-JSON body must not turn
    # a successful send into a retry (the client would get it twice).
    try:
        data = response.json() if response.content else {}
    except ValueError:
        data = {}
    return data.get("id") or data.get("message_id")
