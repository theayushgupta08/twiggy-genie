from fastapi.testclient import TestClient
from app.main import app
from app import push

client = TestClient(app)


def fresh():
    token = client.post(
        "/api/test-token",
        json={"city": "Pune", "budget": 500, "diet": "veg", "allergens": []},
    ).json()["token"]
    return {"Authorization": "Bearer " + token}


def test_private_push_settings():
    one, two = fresh(), fresh()
    assert client.post("/api/push/key", headers={"X-Twiggy": "web"}).status_code == 401
    key = client.post("/api/push/key", headers=one).json()
    assert set(key) == {"public", "enabled"}
    assert key["public"] != client.post("/api/push/key", headers=two).json()["public"]
    payload = {"keys": {"p256dh": "B" * 87, "auth": "A" * 22}}
    for endpoint in [
        "http://localhost:8000",
        "https://example.com/",
        "https://fcm.googleapis.com/other",
        "https://fcm.googleapis.com.evil.example/fcm/send/hi",
    ]:
        assert (
            client.put(
                "/api/push", headers=one, json=payload | {"endpoint": endpoint}
            ).status_code
            == 422
        )
    payload["endpoint"] = "https://fcm.googleapis.com/fcm/send/test"
    assert client.put("/api/push", headers=one, json=payload).json()["enabled"]
    assert not client.get("/api/push", headers=two).json()["enabled"]
    assert client.get("/api/chat", headers=one).json() == []
    assert (
        client.post("/api/push/watching?visible=true", headers=one).status_code == 200
    )
    assert not client.delete("/api/push", headers=one).json()["enabled"]


def test_active_view_suppresses_push(monkeypatch):
    delivered = []
    monkeypatch.setattr(
        push, "webpush", lambda **kwargs: delivered.append(kwargs["data"])
    )
    pair = push.Vapid()
    pair.generate_keys()
    pem = pair.private_pem().decode()
    for deadline in [push.time.time() + 10, 0]:
        push.send("user", "device", {"watching": deadline}, pem, "test", "ACCEPTED")
    assert len(delivered) == 1 and "ACCEPTED" in delivered[0]


def test_notification_is_encrypted_before_network(monkeypatch):
    import base64
    import secrets
    import requests
    from uuid import uuid4
    from cryptography.hazmat.primitives import serialization

    def encode(data):
        return base64.urlsafe_b64encode(data).decode().rstrip("=")

    recipient = push.Vapid()
    recipient.generate_keys()
    server = push.Vapid()
    server.generate_keys()
    key = recipient.public_key.public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    subscription = {
        "endpoint": "https://fcm.googleapis.com/fcm/send/test",
        "keys": {"p256dh": encode(key), "auth": encode(secrets.token_bytes(16))},
    }
    requests_sent = []

    def send(self, *args, **kwargs):
        requests_sent.append(kwargs)
        response = requests.Response()
        response.status_code = 201
        return response

    monkeypatch.setattr(requests.Session, "post", send)
    oid = uuid4()
    push.send(
        "demo", "digest", subscription, server.private_pem().decode(), oid, "PREPARING"
    )
    assert len(requests_sent) == 1
    request = requests_sent[0]
    assert request["allow_redirects"] is False
    assert (
        request["data"]
        and b"PREPARING" not in request["data"]
        and str(oid).encode() not in request["data"]
    )
    assert "authorization" in {k.lower() for k in request["headers"]}


def test_background_transitions(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from uuid import uuid4
    from app import orders

    user = SimpleNamespace(id=uuid4())
    states = iter(
        ["PLACED", "PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
    )
    sent = []

    async def immediately(seconds):
        pass

    monkeypatch.setattr(push.asyncio, "sleep", immediately)
    monkeypatch.setattr(push, "begin", lambda *args: True)
    monkeypatch.setattr(push, "recipients", lambda uid: ("key", {"one": {}}))
    monkeypatch.setattr(push, "send", lambda *args: sent.append(args[-1]))
    monkeypatch.setattr(
        orders, "read_order", lambda *args: SimpleNamespace(status=next(states))
    )
    asyncio.run(push.follow(user, uuid4()))
    assert sent == list(orders.STAGES[1:])
