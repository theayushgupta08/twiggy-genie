"""Each operation can be done by talking to Genie."""

import json

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def talk(monkeypatch):
    for key in ("GEMINI_API_KEY", "GROQ_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("TWIGGY_LOCAL_TRANSPORT", "1")
    with TestClient(
        app, base_url="https://testserver", headers={"X-Twiggy": "web"}
    ) as client:
        client.post("/api/auth/demo", json={}).raise_for_status()
        profile = {"diet": "nonveg", "allergens": [], "budget": 5000, "address": ""}
        client.put(
            "/api/profile", json={**profile, "city": "Bengaluru"}
        ).raise_for_status()
        seen = {"id": None}

        def say(message):
            body = {"message": message, "conversation_id": seen["id"]}
            for line in client.post("/api/chat", json=body).text.split("\n\n"):
                if line.startswith("data: "):
                    event = json.loads(line[6:])
                    seen["id"] = event.get("id") or seen["id"]
                    if "turn" in event:
                        turn = event["turn"]
            return turn

        say.client = client
        say.cart = lambda: [
            i["quantity"] for i in client.get("/api/cart").json()["items"]
        ]
        yield say


def test_an_order_from_first_word_to_status(talk):
    assert talk("add pizza")["counting"]
    assert talk.cart() == [1]
    assert not talk("to")["counting"]
    assert talk.cart() == [2]
    assert "₹" in talk("show my card")["answer"]
    asked = talk("checkout")
    assert asked["needs_address"] and not asked["pending"]
    # A spoken address continues to the preview. It is not consent to order.
    ready = talk("Flat 4, Rice Mill Road")
    assert ready["pending"] and "Rice Mill Road" in ready["answer"]
    assert talk.client.get("/api/orders").json()["orders"] == []
    assert talk("yes")["placed"]
    assert "placed" in talk("what is the status of my order")["answer"]
    assert "recent orders" in talk("my orders")["answer"]
    assert "cancelled" in talk("cancel my order")["answer"].lower()


def test_a_stated_quantity_is_not_asked_again(talk):
    turn = talk("add two pizza")
    assert not turn["counting"] and talk.cart() == [2]


def test_an_unclear_quantity_is_asked_again(talk):
    talk("add pizza")
    assert "How many" in talk("banana hammock")["answer"]
    talk("three")
    assert talk.cart() == [3]


def test_delivery_details(talk):
    assert "12 MG Road" in talk("change my address to 12 MG Road")["answer"]
    talk("change my address")
    talk("5 Park Street")
    assert talk.client.get("/api/profile").json()["address"] == "5 Park Street"
    talk("set my budget to 750")
    assert talk.client.get("/api/profile").json()["budget"] == 750
    talk("change my city to Pune")
    saved = talk.client.get("/api/profile").json()
    # The old street is in the old city.
    assert saved["city"] == "Pune" and saved["address"] == ""


def test_the_city_stays_while_the_cart_belongs_to_it(talk):
    talk("add pizza")
    assert "clear cart" in talk("change my city to Pune")["answer"]
    assert talk.client.get("/api/profile").json()["city"] == "Bengaluru"


def test_saved_allergies_are_not_changed_by_voice(talk):
    assert "Profile" in talk("change my allergies to none")["answer"]


def test_a_listed_restaurant_can_be_opened(talk):
    listed = talk("show restaurants")["answer"].splitlines()
    name = listed[2].split(" · ")[0]
    assert talk("the second one")["answer"].startswith(name)
