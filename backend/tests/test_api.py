from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    assert client.get("/api/health").json() == {"status": "ok"}


def test_fixture_contract():
    response = client.get("/api/catalogue")
    assert response.status_code == 200
    data = response.json()
    assert data["source"] == "synthetic"
    assert len(data["cities"]) == 6
    for menu in data["cities"].values():
        assert len({item["id"] for item in menu}) == len(menu) == 6
        assert all(item["price_inr"] > 0 and item["allergens"] for item in menu)
        assert any("Peanut" in item["allergens"] for item in menu)
