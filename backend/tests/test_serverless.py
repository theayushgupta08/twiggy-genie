"""Exercise the serverless path without starting a lifespan or TCP listener."""

import json

from fastapi.testclient import TestClient

from app.main import app


def test_embedded_streamable_http(monkeypatch):
    monkeypatch.setenv("TWIGGY_LOCAL_TRANSPORT", "1")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    client = TestClient(app)
    profile = {"diet": "veg", "budget": 500, "city": "Bengaluru", "allergens": []}
    token = client.post("/api/eval/token", json=profile).json()["token"]
    headers = {"Authorization": "Bearer " + token}
    assert client.post("/mcp", json={}).status_code == 401
    response = client.post(
        "/api/chat", json={"message": "order a pizza"}, headers=headers
    )
    response.raise_for_status()
    events = [
        json.loads(line[6:])
        for line in response.text.splitlines()
        if line.startswith("data: ")
    ]
    turn = events[-1]["turn"]
    assert turn["pending"]
    assert turn["usage"]["provider"] == "rules"
    assert [event["tool"]["name"] for event in events if "tool" in event] == [
        "view_cart",
        "search_restaurants",
        "add_to_cart",
        "preview_order",
    ]
    assert "".join(e.get("delta", "") for e in events) == turn["answer"]
    assert client.get("/api/orders", headers=headers).json()["orders"] == []


def test_vercel_rewrite_metadata(monkeypatch):
    monkeypatch.setenv("TWIGGY_LOCAL_TRANSPORT", "1")
    client = TestClient(app)
    query = "?city=Pune&path=catalogue&dish_terms=chicken&dish_terms=burger"
    response = client.get("/api/catalogue" + query).raise_for_status().json()
    assert response["dishes"]
    assert all(
        d["city"] == "Pune"
        and "chicken" in d["name"].lower()
        and "burger" in d["name"].lower()
        for d in response["dishes"]
    )
    assert (
        client.get("/api/restaurants?path=restaurants&unknown=foo").status_code == 422
    )
    monkeypatch.delenv("TWIGGY_LOCAL_TRANSPORT")
    assert client.get("/api/catalogue" + query).status_code == 422


def test_production_hostname(monkeypatch):
    host = "test-genie-seven.vercel.app"
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.setenv("VERCEL_PROJECT_PRODUCTION_URL", host)
    monkeypatch.setenv("MCP_HOSTS", "127.0.0.1:8000")
    client = TestClient(app, base_url="https://" + host)
    profile = {"diet": "veg", "budget": 500, "city": "Bengaluru", "allergens": []}
    token = client.post("/api/eval/token", json=profile).json()["token"]
    headers = {
        "Authorization": "Bearer " + token,
        "Accept": "application/json, text/event-stream",
        "Origin": "https://" + host,
    }
    init = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "1"},
        },
    }
    assert client.post("/mcp", headers=headers, json=init).status_code == 200
    assert (
        client.post(
            "/mcp", headers={**headers, "Host": "untrusted.example"}, json=init
        ).status_code
        == 421
    )
    assert (
        client.post(
            "/mcp",
            headers={**headers, "Origin": "https://untrusted.example"},
            json=init,
        ).status_code
        == 403
    )
