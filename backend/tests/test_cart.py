from concurrent.futures import ThreadPoolExecutor
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
profile = {"diet": "veg", "budget": 500, "city": "Bengaluru", "allergens": []}
cart = "/api/cart"
items = cart + "/items"
first = "syn-01-01-01"


def session(**changes):
    token = client.post("/api/eval/token", json=profile | changes).json()["token"]
    return {"Authorization": "Bearer " + token}


def add(headers, item_id=first, quantity=1):
    return client.post(
        items, json=dict(item_id=item_id, quantity=quantity), headers=headers
    )


def view(headers):
    return client.get(cart, headers=headers).raise_for_status().json()


def test_cart_lifecycle():
    a, b = session(budget=100), session()
    assert client.get(cart).status_code == 401
    assert add({}).status_code == 403
    assert add({"X-Twiggy": "web"}).status_code == 401
    assert view(a)["revision"] == 0
    initial = add(a).raise_for_status().json()
    price = initial["items"][0]["dish"]["price_inr"]
    assert initial["over_budget"] and initial["total_inr"] == price
    assert add(a, quantity=2).json()["total_inr"] == 3 * price
    path = items + "/" + first
    assert (
        client.patch(path, json={"quantity": 2}, headers=a).json()["total_inr"]
        == 2 * price
    )
    assert view(b)["items"] == []
    assert client.delete(path, headers=b).status_code == 404
    assert client.patch(path, json={"quantity": 1}, headers=b).status_code == 404
    assert view(a)["revision"] == 3
    assert client.delete(path, headers=a).json()["total_inr"] == 0
    add(a)
    both = add(a, "syn-01-01-02").json()
    assert both["total_inr"] == sum(i["subtotal_inr"] for i in both["items"])
    assert both["eta_minutes"] == max(i["dish"]["eta_minutes"] for i in both["items"])
    assert client.delete(cart, headers=a).json()["items"] == []


@pytest.mark.parametrize(
    "item,options",
    [
        ("syn-01-14-01", {}),
        ("syn-02-01-01", {}),
        ("syn-01-01-04", {}),
        ("syn-01-01-02", {"diet": "jain"}),
        ("syn-01-01-04", {"diet": "eggetarian"}),
        ("syn-01-01-02", {"allergens": ["peanuts"]}),
    ],
)
def test_reject(item, options):
    a = session(**options)
    assert add(a, item).status_code == 409
    assert view(a)["items"] == []


def test_profile_change():
    a = session()
    assert add(a).is_success
    client.put(
        "/api/profile", headers=a, json=profile | {"allergens": ["Milk"]}
    ).raise_for_status()
    assert view(a)["issues"]
    assert (
        client.patch(items + "/" + first, headers=a, json={"quantity": 2}).status_code
        == 409
    )
    assert client.delete(items + "/" + first, headers=a).is_success


def test_invalid_updates_preserve_cart():
    a = session()
    assert add(a, "missing").status_code == 404
    for q in [True, 0, 100, 1.5]:
        assert add(a, quantity=q).status_code == 422
    before = add(a, quantity=99).json()
    assert add(a).status_code == 422
    assert add(a, "syn-01-02-01").status_code == 409
    assert view(a) == before


def test_atomic_adds():
    a = session()
    with ThreadPoolExecutor(max_workers=4) as workers:
        responses = list(workers.map(add, [a] * 4))
    assert all(r.is_success for r in responses)
    assert view(a)["items"][0]["quantity"] == 4


def test_retry_and_request_trace():
    a = session() | {"Idempotency-Key": "test-retry"}
    with ThreadPoolExecutor(2) as pool:
        replies = list(
            pool.map(
                lambda _: client.post(items, json={"item_id": first}, headers=a),
                range(2),
            )
        )
    assert all(r.json()["total_inr"] == 229 for r in replies)
    assert replies[0].headers["x-request-id"] != replies[1].headers["x-request-id"]
    assert "no-store" in replies[0].headers["cache-control"]
    assert (
        client.post(
            items, json={"item_id": first, "quantity": 2}, headers=a
        ).status_code
        == 409
    )
    assert client.get("/api/chat", headers=a).json() == []


def test_rate_limit_is_bounded():
    from app.operations import Windows

    limit = Windows()
    assert limit.accept("a", 1, 0)
    assert not limit.accept("a", 1, 1)
    assert limit.accept("b", 1, 1)
    assert limit.accept("a", 1, 60)
