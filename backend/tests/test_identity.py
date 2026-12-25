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
    response = client.post("/api/test-token", json={**base, "diet": diet})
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
        token = c.post("/api/test-token", json=base).json()["token"]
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
        assert c.post("/api/test-token", json={**base, **invalid}).status_code == 422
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


def test_account_controls(monkeypatch):
    monkeypatch.delenv("AUTH_EMAIL_DELIVERY", raising=False)
    client = TestClient(app, base_url="https://testserver")
    assert (
        client.post(
            "/api/account/email/recover", json={"email": "x@example.org"}, headers=web
        ).status_code
        == 404
    )
    assert client.get("/api/account/callback?code=no").status_code == 400
    client.post("/api/auth/demo", headers=web).raise_for_status()
    assert client.post("/api/account/logout-all", headers=web).is_success
    assert client.get("/api/profile").status_code == 401
    client.post("/api/auth/demo", headers=web).raise_for_status()
    assert client.request(
        "DELETE", "/api/account", headers=web, json={"confirm": "DELETE"}
    ).is_success
    assert client.get("/api/profile").status_code == 401


def test_pkce_flow(monkeypatch):
    from app import account
    from uuid import uuid4

    monkeypatch.setenv("AUTH_GOOGLE", "1")
    monkeypatch.setenv("PUBLIC_ORIGIN", "https://testserver")
    monkeypatch.setenv("SUPABASE_AUTH_URL", "https://auth.example.org")
    client = TestClient(app, base_url="https://testserver", follow_redirects=False)
    r = client.get("/api/account/google")
    assert "code_challenge=" in r.headers["location"]

    def exchange(path, body):
        assert len(body["code_verifier"]) >= 43 and body["auth_code"] == "test"
        return {"access_token": "mock", "user": {"id": str(uuid4())}}

    monkeypatch.setattr(account, "upstream", exchange)
    assert client.get("/api/account/callback?code=test").status_code == 303
    assert client.get("/api/profile").json()["kind"] == "member"


def test_a_test_token_may_leave_out_the_budget():
    """Everyday diet spellings vary too."""
    from pydantic import ValidationError

    from app.identity import TokenProfile, Profile

    given = {"diet": "Vegetarian", "allergens": ["peanut"], "city": "Pune"}
    profile = TokenProfile.model_validate(given)
    assert profile.diet == "veg" and profile.budget == 500
    try:
        Profile.model_validate(given)
    except ValidationError:
        return
    raise AssertionError("A saved profile must still state its budget")


def test_the_earlier_token_address_still_works():
    body = {"diet": "veg", "allergens": [], "city": "Pune"}
    for path in ("/api/test-token", "/api/eval/token"):
        with TestClient(app) as c:
            token = c.post(path, json=body).raise_for_status().json()["token"]
            headers = {"Authorization": "Bearer " + token}
            assert c.get("/api/profile", headers=headers).json()["city"] == "Pune"
    assert "/api/eval/token" not in app.openapi()["paths"]
