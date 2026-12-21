import asyncio

from app.genie import decide
from app.intent import parse


def test_limits():
    plan = parse("order spicy vegetarian food under ₹300 within 30 minutes, no peanuts")
    assert (
        plan.veg
        and plan.spice == 3
        and plan.eta == 30
        and plan.budget == 299
        and "peanut" in plan.exclude
    )
    assert parse("make it two").quantity == 2
    assert parse("swap paneer for something less spicy").mild


def test_no_implicit_consent():
    async def forbidden(*args, **kwargs):
        raise AssertionError("No commerce tool allowed")

    assert "no active" in asyncio.run(decide("yes", {}, forbidden, {}))
    state = {"pending": {"id": "abc", "step": None}}
    asyncio.run(decide("no", state, forbidden, {}))
    assert "pending" not in state


def test_language():
    from app.language import detect, localize

    assert parse("veggie pizza no peanuts").exclude == ["peanut"]
    assert not parse("veggie").query
    assert parse("मुझे दो समोसे चाहिए").quantity == 2
    assert detect("pizza chahiye") == "mixed"
    assert "हाँ" in localize("Reply yes or no.", detect("पनीर"))


def test_all_food_words_are_required():
    assert set(parse("order chicken pizza").terms) == {"chicken", "pizza"}
    assert parse("order a veggie burger").terms == ["burger"]
    assert parse("order egg-free ramen").terms == ["ramen"]


def test_model_cannot_select_other_tools_or_relax_constraints(monkeypatch):
    from app import intent
    import httpx

    call = {"name": "food_request", "args": {"action": "clear"}}

    async def respond(self, url, **kwargs):
        result = {"candidates": [{"content": {"parts": [{"functionCall": call}]}}]}
        return httpx.Response(200, json=result, request=httpx.Request("POST", url))

    monkeypatch.setenv("GEMINI_API_KEY", "synthetic")
    monkeypatch.setattr(httpx.AsyncClient, "post", respond)
    text = "Order two veggie burgers under ₹400 without peanuts"
    fallback, usage = asyncio.run(intent.interpret(text))
    assert usage["provider"] == "rules-fallback"
    assert fallback.action == "add"
    call["args"] = {"action": "add", "budget": 999, "quantity": 1, "veg": False}
    plan, usage = asyncio.run(intent.interpret(text))
    assert usage["provider"] != "rules-fallback"
    assert (
        plan.quantity == 2
        and plan.veg
        and plan.budget == 399
        and "peanut" in plan.exclude
    )


def test_explicit_order_gets_a_preview_instead_of_a_suggestion(monkeypatch):
    from app import intent
    import httpx

    async def respond(self, url, **kwargs):
        call = {"name": "food_request", "args": {"action": "suggest"}}
        payload = {"candidates": [{"content": {"parts": [{"functionCall": call}]}}]}
        return httpx.Response(200, json=payload, request=httpx.Request("POST", url))

    monkeypatch.setenv("GEMINI_API_KEY", "synthetic")
    monkeypatch.setattr(httpx.AsyncClient, "post", respond)
    food = "spicy vegetarian food under ₹300, no peanuts, within 30 minutes"
    order, _ = asyncio.run(intent.interpret("Order " + food))
    assert order.action == "add"
    assert order.budget == 299 and order.eta == 30 and "peanut" in order.exclude
    suggestion, _ = asyncio.run(intent.interpret("Recommend " + food))
    assert suggestion.action == "suggest"


def test_stale_card_never_mutates_cart():
    async def forbidden(*args, **kwargs):
        raise AssertionError("Unexpected mutation")

    assert "expired" in asyncio.run(decide("Add option 3", {}, forbidden, {}))


def test_cheaper_keeps_previous_search(monkeypatch):
    from app import intent

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    state = {
        "search": intent.parse("Find vegetarian pizza under ₹500").model_dump(),
        "price": 350,
    }

    async def tools(name, **params):
        if name == "view_cart":
            return {
                "items": [],
                "total_inr": 0,
                "budget_inr": 500,
                "max_total_inr": None,
            }
        assert name == "search_restaurants" and params["veg"] and params["q"] == "pizza"
        assert params["max_price"] == 349
        return {"restaurants": []}

    assert "No matching" in asyncio.run(decide("something cheaper", state, tools, {}))


def test_provider_limit_exposes_only_safe_reason(monkeypatch):
    import httpx
    from app import intent

    async def limited(self, url, **kwargs):
        return httpx.Response(
            429, text="private diagnostic", request=httpx.Request("POST", url)
        )

    monkeypatch.setenv("GEMINI_API_KEY", "synthetic")
    monkeypatch.setattr(httpx.AsyncClient, "post", limited)
    plan, usage = asyncio.run(intent.interpret("Order pizza"))
    assert plan.action == "add"
    assert usage == {
        "provider": "rules-fallback",
        "tokens": 0,
        "reason": "provider limit",
    }
