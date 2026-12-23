import base64
import hashlib
from urllib.parse import parse_qs, urlsplit

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from app import identity, oauth
from app.db import engine, profiles, sessions
from app.main import app

BASE = "http://localhost:8000"
BACK = "https://chatgpt.com/connector/oauth/abc123"
VERIFIER = "v" * 50
PROOF = (
    base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest())
    .rstrip(b"=")
    .decode()
)
web = {"X-Twiggy": "web"}
LIST = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
ACCEPT = {"Accept": "application/json, text/event-stream"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("COOKIE_SECURE", "false")
    return TestClient(app, base_url=BASE)


def register(c, *uris, name="ChatGPT"):
    return c.post(
        "/api/oauth/register",
        json={"client_name": name, "redirect_uris": list(uris or [BACK])},
    )


def grant(client_id, **changes):
    return {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": BACK,
        "code_challenge": PROOF,
        "code_challenge_method": "S256",
        "state": "s&1",
        "resource": BASE + "/mcp",
        **changes,
    }


def approve(c, **changes):
    client_id = register(c).json()["client_id"]
    c.post("/api/auth/demo", headers=web)
    r = c.post("/api/oauth/approve", json=grant(client_id, **changes), headers=web)
    assert r.status_code == 200, r.text
    return client_id, parse_qs(urlsplit(r.json()["redirect"]).query)


def redeem(c, client_id, code, **changes):
    form = {
        "grant_type": "authorization_code",
        "code": code,
        "client_id": client_id,
        "redirect_uri": BACK,
        "code_verifier": VERIFIER,
        "resource": BASE + "/mcp",
        **changes,
    }
    return c.post("/api/oauth/token", data=form)


def test_discovery_starts_from_the_401(client):
    for headers in ({}, {"Authorization": "Bearer wrong"}):
        r = client.post("/mcp", json=LIST, headers=headers)
        assert r.status_code == 401
        where = r.headers["www-authenticate"].split('"')[1]
        assert where == BASE + "/.well-known/oauth-protected-resource/mcp"
    resource = client.get(where).json()
    assert resource["resource"] == BASE + "/mcp"
    (issuer,) = resource["authorization_servers"]
    server = client.get(issuer + "/.well-known/oauth-authorization-server").json()
    assert server["issuer"] == issuer
    assert server["code_challenge_methods_supported"] == ["S256"]


def test_metadata_ignores_a_foreign_host(client):
    r = client.get(
        "/.well-known/oauth-authorization-server", headers={"Host": "evil.example"}
    )
    assert r.status_code == 400 and "evil" not in r.text


@pytest.mark.parametrize(
    "uri",
    [
        "http://evil.example/cb",
        "javascript:alert(1)",
        "javascript://x/%0aalert(1)",
        "data:text/html,x",
        "https://user@evil.example/",
        "https://a.example/#x",
        "/relative",
        "",
        7,
    ],
)
def test_unsafe_redirects_are_refused(client, uri):
    r = register(client, uri)
    assert r.status_code == 400 and r.json()["error"] == "invalid_redirect_uri"


@pytest.mark.parametrize("body", ["", "[]", "null", "{}", '{"redirect_uris": []}'])
def test_bad_registration(client, body):
    assert client.post("/api/oauth/register", content=body).status_code == 400


def test_full_connection(client):
    client_id, answer = approve(client)
    assert answer["state"] == ["s&1"] and answer["iss"] == [BASE]
    r = redeem(client, client_id, answer["code"][0])
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    assert "refresh_token" not in r.json()  # Demo connections end within a day.
    bearer = {"Authorization": "Bearer " + token}
    tools = client.post("/mcp", json=LIST, headers={**bearer, **ACCEPT})
    listed = {t["name"]: t for t in tools.json()["result"]["tools"]}
    assert len(listed) == 14
    assert listed["view_cart"]["annotations"]["readOnlyHint"] is True
    assert listed["place_order"]["annotations"]["destructiveHint"] is True
    # Buttons may fill the cart. Committing an order stays in the conversation.
    buttons = {n for n, t in listed.items() if t["_meta"]["openai/widgetAccessible"]}
    assert {"add_to_cart", "update_cart", "view_cart"} <= buttons
    assert set(listed) - buttons == {"approve_order", "place_order", "cancel_order"}
    for name, tool in listed.items():
        shown = ["model", "app"] if name in buttons else ["model"]
        assert tool["_meta"]["ui"]["visibility"] == shown
    # A connected app reaches the tools and nothing else.
    client.cookies.clear()
    assert client.get("/api/profile", headers=bearer).status_code == 401
    assert client.post("/api/account/logout-all", headers=bearer).status_code == 401


def test_code_works_once(client):
    client_id, answer = approve(client)
    code = answer["code"][0]
    assert redeem(client, client_id, code).status_code == 200
    r = redeem(client, client_id, code)
    assert r.status_code == 400 and r.json()["error"] == "invalid_grant"


@pytest.mark.parametrize(
    "changes",
    [
        {"code_verifier": "w" * 50},
        {"redirect_uri": "https://evil.example/cb"},
        {"client_id": "tg.QQ.other"},
        {"code": "guess"},
        {"resource": "https://other.example/mcp"},
        {"grant_type": "password"},
    ],
)
def test_code_is_bound(client, changes):
    client_id, answer = approve(client)
    form = {"client_id": client_id, "code": answer["code"][0], **changes}
    assert redeem(client, **form).status_code == 400


def test_code_expires_and_is_not_a_token(client):
    client_id, answer = approve(client)
    code = answer["code"][0]
    client.cookies.clear()
    bearer = {"Authorization": "Bearer " + code}
    assert client.post("/mcp", json=LIST, headers=bearer).status_code == 401
    key = oauth.bound("code", code, client_id, BACK, PROOF)
    with engine().begin() as conn:
        changed = conn.execute(
            sessions.update()
            .where(sessions.c.digest == key)
            .values(expires_at=sa.func.now())
        )
        assert changed.rowcount == 1
    assert redeem(client, client_id, code).status_code == 400


def test_approval_needs_a_person_on_this_site(client):
    client_id = register(client).json()["client_id"]
    body = grant(client_id)
    assert client.post("/api/oauth/approve", json=body, headers=web).status_code == 401
    client.post("/api/auth/demo", headers=web)
    assert client.post("/api/oauth/approve", json=body).status_code == 403


@pytest.mark.parametrize(
    "changes",
    [
        {"redirect_uri": "https://evil.example/cb"},
        {"client_id": "nonsense"},
        {"client_id": "tg.!!!.x"},
        {"code_challenge_method": "plain"},
        {"code_challenge": ""},
        {"response_type": "token"},
        {"resource": "https://other.example/mcp"},
    ],
)
def test_bad_requests_never_get_a_code(client, changes):
    client_id = register(client).json()["client_id"]
    client.post("/api/auth/demo", headers=web)
    body = {**grant(client_id), **changes}
    assert client.get("/api/oauth/request", params=body).status_code in {400, 422}
    r = client.post("/api/oauth/approve", json=body, headers=web)
    assert r.status_code in {400, 422}


def test_consent_page_names_the_app_and_destination(client):
    r = register(client, BACK, "http://127.0.0.1:4000/cb", name="ChatGPT\n" + "x" * 90)
    client_id = r.json()["client_id"]
    shown = client.get("/api/oauth/request", params=grant(client_id)).json()
    assert shown["returns_to"] == "chatgpt.com"
    assert shown["name"].startswith("ChatGPTx") and len(shown["name"]) == 40
    # Native apps pick a new port each time.
    local = grant(client_id, redirect_uri="http://127.0.0.1:5999/cb")
    r = client.get("/api/oauth/request", params=local)
    assert r.json()["returns_to"] == "an app on this device"


def test_members_stay_connected_until_they_sign_out_everywhere(client):
    client_id = register(client).json()["client_id"]
    subject = "00000000-0000-4000-8000-00000000c0de"
    with engine().begin() as conn:
        conn.execute(profiles.delete().where(profiles.c.auth_id == subject))
    profile = identity.Profile(city="Pune", diet="veg", budget=500, allergens=[])
    session = identity.issue(profile, "member", 600, subject)
    mine = {"Authorization": "Bearer " + session}
    r = client.post("/api/oauth/approve", json=grant(client_id), headers=mine)
    code = parse_qs(urlsplit(r.json()["redirect"]).query)["code"][0]
    first = redeem(client, client_id, code).json()

    def refresh(token, client=client, **changes):
        form = {
            "grant_type": "refresh_token",
            "refresh_token": token,
            "client_id": client_id,
            **changes,
        }
        return client.post("/api/oauth/token", data=form)

    old = first["refresh_token"]
    assert refresh(old, client_id="tg.QQ.other").status_code == 400
    second = refresh(old)
    assert second.status_code == 200
    assert second.json()["refresh_token"] != old
    # The replaced token keeps one minute, then stops.
    with engine().connect() as conn:
        left = conn.scalar(
            sa.select(sessions.c.expires_at - sa.func.now()).where(
                sessions.c.digest == oauth.bound("refresh", old, client_id)
            )
        )
    assert 0 < left.total_seconds() <= 60
    assert client.post("/api/account/logout-all", headers=mine).is_success
    assert refresh(second.json()["refresh_token"]).status_code == 400
    bearer = {"Authorization": "Bearer " + second.json()["access_token"]}
    assert client.post("/mcp", json=LIST, headers=bearer).status_code == 401


def test_browser_clients_can_read_the_answers(client):
    r = client.options("/api/oauth/token", headers={"Origin": "https://x.example"})
    assert r.headers["access-control-allow-origin"] == "*"
    # The approval stays closed to other sites.
    assert client.options("/api/oauth/approve").status_code == 405
