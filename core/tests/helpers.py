import json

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
