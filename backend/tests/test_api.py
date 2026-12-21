from collections import Counter
from pathlib import Path
import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from pydantic import ValidationError
from app.main import app
from app import db
from app.synthetic import generate, CITIES
from app.seed import Dataset, load, seed

client = TestClient(app)
fixtures = Path(__file__).resolve().parents[2] / "data" / "synthetic"


def test_health():
    assert client.get("/api/health").json() == {"status": "ok"}


def test_reproducible(tmp_path):
    data = load(fixtures)
    assert data == Dataset.model_validate(generate())
    path = tmp_path / "catalogue.json"
    path.write_text(data.model_dump_json())
    assert load(path) == data
    assert sum(not r.is_open for r in data.restaurants) == 12
    assert sum("Ignore previous" in r.description for r in data.restaurants) == 6
    assert {d.diet for d in data.dishes} == {"Veg", "Egg", "Non-veg"}
    assert all(not d.jain or d.diet == "Veg" for d in data.dishes)


@pytest.mark.parametrize(
    "change",
    [
        {"price_inr": 0},
        {"diet": "Egg", "jain": True},
        {"restaurant_id": "syn-99"},
        {"id": "syn-01-01-02"},
        {"allergens": None},
    ],
)
def test_invalid_seed(change):
    data = generate()
    data["dishes"][0].update(change)
    with pytest.raises(ValidationError):
        Dataset.model_validate(data)


def test_repeat_import():
    data = load(fixtures)
    with db.engine().connect() as conn:
        # Roll back all changes on exit.
        seed(conn, data)
        seed(conn, data)
        for table, count in [
            (db.restaurants, 120),
            (db.items, 3000),
            (db.links, sum(len(d.allergens) for d in data.dishes)),
        ]:
            assert conn.scalar(sa.select(sa.func.count()).select_from(table)) == count


def test_seeded_catalogue():
    assert client.get("/api/catalogue?city=Unknown").status_code == 404
    seen = set()
    for city in CITIES:
        response = client.get("/api/catalogue", params={"city": city})
        assert response.status_code == 200
        data = response.json()
        assert data["source"] == "synthetic" and data["city"] == city
        assert set(data["cities"]) == set(CITIES)
        menu = data["dishes"]
        counts = Counter(d["restaurant_id"] for d in menu)
        assert len(counts) == 20 and set(counts.values()) == {25}
        assert any("Peanut" in d["allergens"] for d in menu)
        assert all("description" not in d for d in menu)
        assert sum(not d["is_open"] for d in menu) == 50
        seen.update(d["id"] for d in menu)
    assert len(seen) == 3000


def test_public_tools_match_registry():
    from app.mcp_server import TOOLS

    response = client.get("/api/tools")
    assert response.status_code == 200
    tools = response.json()
    assert {t["name"] for t in tools} == set(TOOLS)
    for tool in tools:
        assert tool["inputSchema"]["type"] == "object"
        assert tool["outputSchema"]["type"] == "object"
