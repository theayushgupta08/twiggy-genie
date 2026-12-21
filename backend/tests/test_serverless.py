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
