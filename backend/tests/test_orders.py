from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from fastapi.testclient import TestClient

from app import db
from app.main import app
from app.orders import stage

client = TestClient(app)


def account():
    profile = {"diet": "veg", "budget": 500, "city": "Bengaluru", "allergens": []}
    token = client.post("/api/eval/token", json=profile).json()["token"]
    return {"Authorization": "Bearer " + token}


def test_order_lifecycle():
    a, b = account(), account()
    client.post(
        "/api/cart/items", headers=a, json={"item_id": "syn-01-01-01"}
    ).raise_for_status()
    token = client.post("/api/checkout/preview", headers=a).json()["confirmation_id"]
    body = {"confirmation_id": token}
    assert client.post("/api/orders", json=body, headers=b).status_code == 409
    assert client.post("/api/orders", json={}, headers=a).status_code == 422
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(
                lambda _: client.post("/api/orders", json=body, headers=a), range(2)
            )
        )
    assert sorted(r.status_code for r in results) == [200, 409]
    order = next(r.json() for r in results if r.is_success)
    assert order["status"] == "PLACED"
    assert (
        client.get("/api/orders", headers=a).json()["orders"][0]["order_id"]
        == order["order_id"]
    )
    assert client.get("/api/orders", headers=b).json()["orders"] == []
    assert client.get("/api/cart", headers=a).json()["items"] == []
    path = "/api/orders/" + order["order_id"]
    assert client.get(path, headers=b).status_code == 404
    assert client.get(path + "/events", headers=b).status_code == 404
    assert client.post(path + "/cancel", headers=b).status_code == 404
    with db.engine().begin() as conn:
        conn.execute(
            db.orders.update()
            .where(db.orders.c.id == order["order_id"])
            .values(placed_at=db.orders.c.placed_at - timedelta(seconds=130))
        )
    assert client.get(path, headers=a).json()["status"] == "DELIVERED"
    assert client.get(path + "/events", headers=a).text == "data: DELIVERED\n\n"
    assert client.post(path + "/cancel", headers=a).status_code == 409


def test_stages():
    assert [stage(t) for t in (0, 30, 60, 90, 120)] == [
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED",
    ]


def test_group_access():
    host, guest = account(), account()
    key = client.post("/api/groups", headers=host).json()["invite"]
    body = {"invite": key, "item_id": "syn-01-01-01"}
    path = "/api/groups/items"
    assert client.post(path, json=body, headers=guest).json() == {"added": True}
    assert client.get("/api/cart", headers=guest).json()["items"] == []
    assert len(client.get("/api/cart", headers=host).json()["items"]) == 1
    client.delete("/api/groups", headers=guest)
    client.delete("/api/groups", headers=host)
    assert client.post(path, json=body, headers=guest).status_code == 404


def test_reorder_uses_owned_order_and_fresh_cart():
    a, b = account(), account()
    client.post(
        "/api/cart/items", headers=a, json={"item_id": "syn-01-01-01"}
    ).raise_for_status()
    token = client.post("/api/checkout/preview", headers=a).json()["confirmation_id"]
    body = {"confirmation_id": token}
    order = client.post("/api/orders", headers=a, json=body).raise_for_status().json()
    path = "/api/orders/" + order["order_id"] + "/reorder"
    assert client.post(path, headers=b).status_code == 404
    assert client.post(path, headers=a).json()["total_inr"] == 229
    assert client.post(path, headers=a).status_code == 409
    assert client.post("/api/orders", headers=a, json=body).status_code == 409


def test_room_privacy_and_rotation():
    host, guest, stranger = account(), account(), account()
    link = client.post("/api/groups", headers=host).json()
    path = "/api/groups/room"
    client.post(
        "/api/groups/items", json=link | {"item_id": "syn-01-01-01"}, headers=guest
    ).raise_for_status()
    assert client.post(path, json=link | {"ready": True}, headers=guest).json() == {
        "ready": True,
        "items": 1,
        "total": 229,
    }
    assert client.post(path, json=link, headers=stranger).json() == {
        "ready": False,
        "items": 0,
        "total": 0,
    }
    assert client.post(path, json=link, headers=host).json() == {
        "members": [{"name": "Guest 1", "ready": True, "items": 1, "total": 229}]
    }
    assert client.get("/api/chat", headers=host).json() == []
    new = client.post("/api/groups", headers=host).json()
    assert client.post(path, json=link, headers=guest).status_code == 404
    assert client.post(path, json=new, headers=host).json() == {"members": []}
