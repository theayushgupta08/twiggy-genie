from concurrent.futures import ThreadPoolExecutor

import pytest
import sqlalchemy as sa
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import db
from app.identity import digest
from app.main import app
from app.review import consume

client = TestClient(app)
profile = {"city": "Bengaluru", "budget": 500, "diet": "veg", "allergens": []}
path = "/api/cart/items"
item = "syn-01-01-01"
preview = "/api/checkout/preview"
approve = "/api/checkout/approve"


def account(quantity=1, **changes):
    token = client.post("/api/eval/token", json=profile | changes).json()["token"]
    headers = {"Authorization": "Bearer " + token}
    if quantity:
        client.post(
            path, headers=headers, json={"item_id": item, "quantity": quantity}
        ).raise_for_status()
    with db.engine().connect() as conn:
        uid = conn.scalar(
            sa.select(db.sessions.c.profile_id).where(
                db.sessions.c.digest == digest(token)
            )
        )
    return headers, uid


def review(headers):
    return client.post(preview, headers=headers).raise_for_status().json()


def accept(headers, review, step):
    return client.post(
        approve,
        headers=headers,
        json={"confirmation_id": review["confirmation_id"], "approve": step},
    )


def test_cap_persists_and_wont_relax():
    h, _ = account(0)
    assert client.post(preview, headers=h).status_code == 409
    assert (
        client.post(
            path, headers=h, json={"item_id": item, "max_total_inr": 228}
        ).status_code
        == 409
    )
    client.post(
        path, headers=h, json={"item_id": item, "max_total_inr": 229}
    ).raise_for_status()
    assert client.post(path, headers=h, json={"item_id": item}).status_code == 409
    assert (
        client.patch(
            path + "/" + item, headers=h, json={"quantity": 2, "max_total_inr": 500}
        ).status_code
        == 409
    )
    assert review(h)["cart"]["max_total_inr"] == 229
    assert client.delete("/api/cart", headers=h).json()["max_total_inr"] is None


def test_approval_sequence_and_atomic_consumption():
    h, uid = account(9)
    first = review(h)
    assert first["required_approval"] == "above_budget"
    assert accept(h, first, "high_value").status_code == 409
    second = accept(h, first, "above_budget").raise_for_status().json()
    assert second["required_approval"] == "high_value"
    assert accept(h, first, "above_budget").status_code == 409
    with pytest.raises(HTTPException), db.engine().begin() as conn:
        consume(conn, uid, second["confirmation_id"])
    final = accept(h, second, "high_value").raise_for_status().json()
    assert final["required_approval"] is None
    assert final["expires_at"] == first["expires_at"]
    token = final["confirmation_id"]
    with db.engine().connect() as conn:
        # Simulate rollback before order insertion.
        assert consume(conn, uid, token).total_inr == 2061

    def attempt(_):
        try:
            with db.engine().begin() as conn:
                consume(conn, uid, token)
                return 200
        except HTTPException as exc:
            return exc.status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(attempt, range(2))) == [200, 409]


def test_invalidations():
    h, uid = account(9, budget=5000)
    other, _ = account(9, budget=5000)
    first = review(h)
    assert first["required_approval"] == "high_value"
    assert accept(other, first, "high_value").status_code == 409
    second = review(h)
    assert accept(h, first, "high_value").status_code == 409
    client.patch(path + "/" + item, headers=h, json={"quantity": 10}).raise_for_status()
    assert accept(h, second, "high_value").status_code == 409
    third = review(h)
    client.put(
        "/api/profile", headers=h, json=profile | {"budget": 5000, "address": "new"}
    ).raise_for_status()
    assert accept(h, third, "high_value").status_code == 409
    last = review(h)
    with db.engine().begin() as conn:
        conn.execute(
            db.previews.update()
            .where(db.previews.c.profile_id == uid)
            .values(expires_at=sa.func.now())
        )
    assert accept(h, last, "high_value").status_code == 409


def test_revalidate_price_and_availability():
    h, uid = account()
    token = review(h)["confirmation_id"]
    for table, condition, change in [
        (db.items, db.items.c.id == item, {"price_inr": 230}),
        (db.restaurants, db.restaurants.c.id == "syn-01-01", {"is_open": False}),
    ]:
        with db.engine().connect() as conn:
            conn.execute(table.update().where(condition).values(**change))
            with pytest.raises(HTTPException):
                consume(conn, uid, token)


def test_alias_blocks_add():
    h, _ = account(0, allergens=["मूंगफली"])
    assert (
        client.post(path, headers=h, json={"item_id": "syn-01-01-02"}).status_code
        == 409
    )


def test_profile_allergy_rechecked_before_preview():
    h, _ = account()
    client.put(
        "/api/profile", headers=h, json=profile | {"allergens": ["whey"]}
    ).raise_for_status()
    assert client.post(preview, headers=h).status_code == 409


def test_approval_cannot_override_prices_or_skip_review():
    h, _ = account(9)
    first = review(h)
    forged = {
        "confirmation_id": first["confirmation_id"],
        "approve": "above_budget",
        "total_inr": 1,
    }
    assert client.post(approve, headers=h, json=forged).status_code == 422
    assert accept(h, first, "above_budget").json()["required_approval"] == "high_value"


def test_customer_address_required_and_bound_to_review():
    c = TestClient(app, base_url="https://testserver")
    web = {"X-Twiggy": "web"}
    c.post("/api/auth/demo", headers=web).raise_for_status()
    c.post(
        "/api/cart/items", headers=web, json={"item_id": "syn-01-01-01"}
    ).raise_for_status()
    response = c.post("/api/checkout/preview", headers=web)
    assert response.status_code == 409 and "address" in response.json()["detail"]
    path = "/api/profile/address"
    assert c.patch(path, headers=web, json={"address": "   "}).status_code == 422
    c.patch(path, headers=web, json={"address": "12 Demo Lane"}).raise_for_status()
    old = c.post("/api/checkout/preview", headers=web).json()["confirmation_id"]
    c.patch(path, headers=web, json={"address": "24 Demo Lane"}).raise_for_status()
    assert (
        c.post("/api/orders", headers=web, json={"confirmation_id": old}).status_code
        == 409
    )
    assert c.get("/api/cart").json()["items"]
    new = c.post("/api/checkout/preview", headers=web).json()["confirmation_id"]
    assert (
        c.post("/api/orders", headers=web, json={"confirmation_id": new}).json()[
            "status"
        ]
        == "PLACED"
    )
