from uuid import uuid4
from fastapi.testclient import TestClient
import pytest
import sqlalchemy as sa
from app.main import app
from app import identity as auth
from app.db import engine, sessions

base = dict(city="Pune", budget=500, diet="veg", allergens=["Peanuts", "peanut"])
web = {"X-Twiggy": "web"}


@pytest.mark.parametrize("diet", ["veg", "nonveg", "eggetarian", "jain"])
def test_token(diet):
    client = TestClient(app)
    response = client.post("/api/eval/token", json={**base, "diet": diet})
    assert response.status_code == 200
    assert set(response.json()) == {"token"}
    headers = {"Authorization": "Bearer " + response.json()["token"]}
    assert client.get("/api/profile", headers=headers).json() == {
        **base,
        "diet": diet,
        "allergens": ["peanut"],
        "kind": "eval",
        "address": "",
    }


def test_isolation_and_expiry():
    c = TestClient(app)

    def create():
        token = c.post("/api/eval/token", json=base).json()["token"]
        return {"Authorization": "Bearer " + token}

    one, two = create(), create()
    assert one != two
    assert c.put(
        "/api/profile", json={**base, "address": "Apt 3"}, headers=one
    ).is_success
    assert c.get("/api/profile", headers=two).json()["address"] == ""
    assert (
        c.put(
            "/api/profile", json={**base, "id": str(uuid4())}, headers=one
        ).status_code
        == 422
    )
    assert c.post("/api/auth/logout", headers=one).is_success
    assert c.get("/api/profile", headers=one).status_code == 401
    with engine().begin() as conn:
        conn.execute(
            sessions.update()
            .where(sessions.c.digest == auth.digest(two["Authorization"][7:]))
            .values(expires_at=sa.func.now())
        )
    assert c.get("/api/profile", headers=two).status_code == 401


def test_demo():
    c = TestClient(app, base_url="https://testserver")
    assert c.get("/api/profile").status_code == 401
    assert c.post("/api/auth/demo").status_code == 403
    result = c.post("/api/auth/demo", headers=web)
    assert "HttpOnly" in result.headers["set-cookie"]
    assert c.get("/api/profile").json()["kind"] == "demo"
    assert (
        c.get("/api/profile", headers={"Authorization": "Bearer invalid"}).status_code
        == 401
    )
    assert c.put("/api/profile", json=base).status_code == 403
    assert c.put("/api/profile", json=base, headers=web).is_success
    c.post("/api/auth/demo", headers=web)
    assert c.get("/api/profile").json()["city"] == "Bengaluru"


def test_invalid_input():
    c = TestClient(app)
    for invalid in [
        {"budget": 0},
        {"diet": "vegan"},
        {"allergens": [" "]},
        {"city": ""},
    ]:
        assert c.post("/api/eval/token", json={**base, **invalid}).status_code == 422
    response = c.post(
        "/api/auth/login", headers=web, json={"email": "bad", "password": "private"}
    )
    assert response.status_code == 422 and "private" not in response.text


def test_confirmation_pending(monkeypatch):
    import httpx

    monkeypatch.setenv("SUPABASE_AUTH_URL", "https://example.org")
    monkeypatch.setattr(
        auth.httpx,
        "post",
        lambda *args, **kwargs: httpx.Response(
            200,
            json={"id": str(uuid4())},
            request=httpx.Request("POST", "https://example.org"),
        ),
    )
    c = TestClient(app)
    assert c.post(
        "/api/auth/signup",
        headers=web,
        json={"email": "user@example.org", "password": "placeholder"},
    ).json() == {"status": "confirm_email"}
    assert not c.cookies
