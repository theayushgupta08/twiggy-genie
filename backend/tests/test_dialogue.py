"""Conversations that once dropped, reversed or forgot what a person said."""

import asyncio

import pytest

from app import dialogue
from app.genie import decide, visible
from app.intent import parse


def dish(id="D1", **changes):
    return {
        "id": id,
        "restaurant_id": "R1",
        "restaurant": "Cafe",
        "name": "Dal Makhani",
        "cuisine": "North Indian",
        "diet": "Veg",
        "jain": False,
        "spice": 2,
        "allergens": ["dairy"],
        "price_inr": 100,
        "rating": 4.5,
        "eta_minutes": 20,
        **changes,
    }


def cart(*dishes):
    return {
        "items": [
            {"dish": d, "quantity": 1, "subtotal_inr": d["price_inr"]} for d in dishes
        ],
        "total_inr": sum(d["price_inr"] for d in dishes),
        "budget_inr": 500,
        "max_total_inr": None,
        "eta_minutes": 20,
    }


async def forbidden(name, **kwargs):
    raise AssertionError("Unexpected tool " + name)


def say(text, state, call=forbidden):
    return asyncio.run(decide(text, state, call, {}))


@pytest.fixture(autouse=True)
def rules_only(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


@pytest.mark.parametrize(
    "text,limit",
    [
        ("kuch teekha khana hai 200 ke andar", 200),
        ("₹300 se kam mein biryani chahiye", 299),
        ("मुझे डोसा चाहिए 500 के अंदर", 500),
        ("no more than 250 rupees, biryani", 250),
        ("food under three hundred", 299),
        ("order idli under 1k", 999),
        ("thali under 1,500", 1499),
        ("biryani between 200 and 400", 400),
        ("biryani within 1 hour", None),
    ],
)
def test_every_spoken_limit_is_read(text, limit):
    assert parse(text).budget == limit


@pytest.mark.parametrize(
    "text,minutes",
    [
        ("spicy food in half an hour", 30),
        ("dosa within 1 hour", 60),
        ("dosa in 25 min", 25),
    ],
)
def test_delivery_time_is_read(text, minutes):
    assert parse(text).eta == minutes


@pytest.mark.parametrize(
    "text",
    [
        "nothing spicy please, some rice",
        "not too spicy noodles",
        "don't order anything spicy",
        "teekha nahi chahiye, dosa",
    ],
)
def test_rejecting_heat_never_asks_for_heat(text):
    plan = parse(text)
    assert plan.mild and not plan.spice


def test_rejected_dish_is_not_requested():
    plan = parse("I don't want paneer, order a curry")
    assert plan.avoid == ["paneer"] and "paneer" not in plan.terms
    assert parse("not too spicy noodles").terms == ["noodle"]
    assert parse("food without onion or garlic").unlabelled == ["onion", "garlic"]


@pytest.mark.parametrize(
    "text,expected",
    [
        ("I'm allergic to mustard, order something spicy", ["mustard"]),
        ("allergic to peanuts, eggs and soy", ["peanut", "egg", "soy"]),
        ("I'm allergic to milk, order paneer tikka", ["milk"]),
        ("I have a nut allergy, suggest dessert", ["nuts"]),
        ("mujhe doodh se allergy hai", ["milk"]),
        ("मुझे दूध से एलर्जी है", ["milk"]),
        ("I'm not allergic to anything, order dosa", []),
    ],
)
def test_stated_allergies(text, expected):
    from app.restrictions import allergens

    assert allergens(text) == expected


def test_allergy_is_remembered_after_clearing_the_cart():
    state = {}
    assert "avoid milk" in say("I am allergic to milk", state)

    async def cleared(name, **kwargs):
        assert name == "clear_cart"

    say("clear cart", state, cleared)
    seen = []

    async def menu(name, **kwargs):
        if name == "view_cart":
            return cart()
        # Even if search returned an unsafe dish, it must not be offered or added.
        assert name == "search_restaurants"
        seen.append(kwargs["exclude_allergens"])
        return {"restaurants": [{"dishes": [dish()]}]}

    assert "No matching" in say("order dal", state, menu)
    assert seen and all(names == ["milk"] for names in seen)


def test_unlabelled_allergen_fails_closed():
    async def only_cart(name, **kwargs):
        assert name == "view_cart"
        return cart()

    state = {}
    answer = say("I'm allergic to mustard, order dosa", state, only_cart)
    assert "doesn't label mustard" in answer
    # The next message does not mention it, and must still be blocked.
    assert "mustard" in say("order dosa", state, only_cart)


def test_late_allergy_blocks_checkout_of_an_existing_cart():
    state = {}
    say("I'm allergic to milk", state)

    async def review(name, **kwargs):
        assert name == "preview_order"
        return {"cart": cart(dish()), "confirmation_id": "x", "required_approval": None}

    assert "contains milk" in say("review my order", state, review)
    assert "pending" not in state


def test_stated_diet_applies_to_later_requests():
    state = {}
    say("I'm vegetarian", state)
    meat = dish(name="Chicken Kathi Roll", diet="Non-veg", allergens=[])
    assert dialogue.rejects(state, meat) == "isn't vegetarian"


def test_consent_words():
    async def place(name, **kwargs):
        assert name == "place_order" and kwargs == {"confirmation_id": "x"}
        return {"order_id": "1", "cart": cart(dish())}

    for text in ("yes", "place order", "Sure"):
        assert "Order placed" in say(
            text, {"pending": {"id": "x", "step": None}}, place
        )
    # An unclear reply neither orders nor loses the review.
    state = {"pending": {"id": "x", "step": None}}
    assert "?" in say("ok", state) and state["pending"]["id"] == "x"
    # "Place order" cannot stand in for approving an amount.
    state = {"pending": {"id": "x", "step": "high_value"}}
    assert "approve the amount" in say("place order", state)
    for text in ("actually no, cancel", "no don't", "cancel my order", "stop"):
        state = {"pending": {"id": "x", "step": None}}
        assert "didn't place" in say(text, state) and "pending" not in state


def test_question_does_not_discard_the_review():
    async def view(name, **kwargs):
        assert name == "view_cart"
        return cart(dish())

    state = {"pending": {"id": "x", "step": None}}
    assert "Contains dairy" in say("what's in it?", state, view)
    assert state["pending"]["id"] == "x"


def test_cancel_only_touches_an_active_order():
    calls = []

    async def tools(name, **kwargs):
        calls.append(name)
        return {
            "orders": [
                {"order_id": "2", "status": status, "cart": cart(dish())}
                for status in statuses
            ]
        }

    statuses = ["DELIVERED"]
    assert "no active order" in say("cancel my order", {}, tools)
    assert "cancel_order" not in calls
    statuses = ["PLACED"]
    assert "Order cancelled" in say("cancel my order", {}, tools)
    assert calls[-1] == "cancel_order"


def test_relative_quantities():
    assert parse("add one more").delta == 1
    assert parse("reduce by one").delta == -1
    assert parse("increase to 5").quantity == 5
    assert parse("order me dinner for 4 under 1000").quantity == 4
    assert parse("under 99 dosa").quantity == 1


def test_trace_hides_the_confirmation_credential():
    assert visible({"confirmation_id": "secret", "q": "", "veg": True}) == {
        "confirmation_id": "hidden",
        "veg": True,
    }


def test_external_assistants_can_exclude_an_allergen_per_request():
    from uuid import uuid4

    from app import mcp_server, safety
    from app.identity import Principal

    user = Principal(
        id=uuid4(),
        digest="x",
        kind="eval",
        diet="nonveg",
        allergens=[],
        city="Bengaluru",
        budget=500,
    )

    def dishes(**kwargs):
        found = mcp_server.search(user, mcp_server.Find(limit=20, **kwargs))
        return [d for r in found.restaurants for d in r.dishes]

    assert any("milk" in safety.expand(d.allergens) for d in dishes())
    safe = dishes(exclude_allergens=["dairy"], max_spice=2)
    assert safe and all(
        "milk" not in safety.expand(d.allergens) and d.spice <= 2 for d in safe
    )
    assert not dishes(exclude_allergens=["mustard"])


def test_loose_model_exclusion_cannot_block_the_whole_menu(monkeypatch):
    from app import intent

    args = {"action": "add", "exclude": ["spicy", "mushroom", "peanuts"]}

    async def reply(model, key, body):
        call = {"functionCall": {"name": "food_request", "args": args}}
        return model, {"candidates": [{"content": {"parts": [call]}}]}

    monkeypatch.setenv("GEMINI_API_KEY", "synthetic")
    monkeypatch.setattr(intent, "extract", reply)
    plan, _ = asyncio.run(intent.interpret("order dosa, leave out the mushroom"))
    assert plan.exclude == ["peanuts"] and plan.avoid == ["mushroom"]
    # A described reaction is kept even though the menu cannot check it.
    plan, _ = asyncio.run(intent.interpret("order dosa, mushroom makes me sick"))
    assert "mushroom" in plan.exclude


def test_model_mood_words_are_not_searched_as_a_dish(monkeypatch):
    from app import intent

    async def reply(model, key, body):
        args = {"action": "suggest", "query": "light dinner"}
        call = {"functionCall": {"name": "food_request", "args": args}}
        return model, {"candidates": [{"content": {"parts": [call]}}]}

    monkeypatch.setenv("GEMINI_API_KEY", "synthetic")
    monkeypatch.setattr(intent, "extract", reply)
    plan, _ = asyncio.run(intent.interpret("what do you recommend for a light dinner?"))
    assert plan.action == "suggest" and not plan.query


@pytest.mark.parametrize(
    "text,guess,kept",
    [
        ("chicken biryani for two", {"cuisine": "Hyderabadi"}, {"cuisine": ""}),
        ("chicken biryani for two", {"cuisine": "Biryani"}, {"cuisine": ""}),
        ("chicken biryani for two", {"budget": 2, "eta": 2}, {"budget": None}),
        ("order a dosa", {"budget": 200, "eta": 30}, {"budget": None, "eta": None}),
        # Limits the person did state survive, even when only the model read them.
        ("biryani, I have 250 with me", {"budget": 250}, {"budget": 250}),
        ("biryani, spend a couple hundred", {"budget": 200}, {"budget": 200}),
        ("biryani for two under 300", {"budget": 2}, {"budget": 299, "quantity": 2}),
        ("south-indian dosa", {"cuisine": "South Indian"}, {"cuisine": "South Indian"}),
        ("कुछ दक्षिण भारतीय", {"cuisine": "South Indian"}, {"cuisine": "South Indian"}),
    ],
)
def test_model_cannot_invent_a_limit(monkeypatch, text, guess, kept):
    from app import intent

    async def reply(model, key, body):
        call = {"functionCall": {"name": "food_request", "args": args}}
        return model, {"candidates": [{"content": {"parts": [call]}}]}

    args = {"action": "add", **guess}
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic")
    monkeypatch.setattr(intent, "extract", reply)
    plan, usage = asyncio.run(intent.interpret(text))
    assert usage["provider"] != "rules-fallback"
    assert {k: getattr(plan, k) for k in kept} == kept
