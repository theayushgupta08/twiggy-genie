"""Input that used to reach the database, or lock a customer out of every dish."""

import pytest
from fastapi.testclient import TestClient

from app import safety
from app.main import app


@pytest.fixture
def person(monkeypatch):
    monkeypatch.setenv("COOKIE_SECURE", "false")
    client = TestClient(app, headers={"X-Twiggy": "web"})
    client.post("/api/auth/demo", json={})
    return client


PROFILE = dict(city="Pune", diet="nonveg", budget=500, allergens=[], address="")


def test_nul_text_is_a_client_error(person):
    add = person.post("/api/cart/items", json={"item_id": "D\x00", "quantity": 1})
    save = person.put("/api/profile", json={**PROFILE, "address": "a\x00b"})
    assert (add.status_code, save.status_code) == (422, 422)


def test_a_city_without_restaurants_cannot_be_saved(person):
    assert person.put("/api/profile", json=PROFILE).status_code == 200
    refused = person.put("/api/profile", json={**PROFILE, "city": "Atlantis"})
    assert refused.status_code == 422
    assert person.get("/api/profile").json()["city"] == "Pune"


def test_blank_chat_message_is_refused(person):
    assert person.post("/api/chat", json={"message": "  "}).status_code == 422


def test_sesame_is_never_labelled_so_it_cannot_be_cleared():
    assert safety.unlabelled(["til"]) == ["sesame"]
    assert safety.unlabelled(["kaju", "nuts", "prawns"]) == []


def test_a_vegetarian_dish_never_shows_the_prawn_photo(person):
    for city in ("Pune", "Delhi"):
        dishes = person.get(f"/api/catalogue?city={city}").json()["dishes"]
        assert not [d for d in dishes if d["diet"] == "Veg" and d["photo"] == "ramen"]
