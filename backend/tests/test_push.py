from fastapi.testclient import TestClient
from app.main import app
from app import push

client = TestClient(app)


def fresh():
    token = client.post(
        "/api/eval/token",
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
