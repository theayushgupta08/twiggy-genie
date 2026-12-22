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
    import httpx

    from app import intent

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
    import httpx

    from app import intent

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
    for text in (
        "Mujhe paneer chahiye",
        "Spicy veg under ₹300 in 30 minutes no peanuts",
    ):
        plan, _ = asyncio.run(intent.interpret(text))
        assert plan.action == "add"
    for text in (
        "Mujhe paneer nahi chahiye",
        "Spicy veg under ₹300 in 30 minutes?",
        "Find pizza",
    ):
        plan, _ = asyncio.run(intent.interpret(text))
        assert plan.action == "suggest"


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


def test_provider_retry_only_on_transient_failures(monkeypatch):
    import httpx

    from app import intent

    monkeypatch.setenv("GEMINI_API_KEY", " synthetic ")
    monkeypatch.setenv("GEMINI_MODEL", " models/gemini-3.1-flash-lite\n")
    calls = []

    async def respond(self, url, **kwargs):
        expected = "3.5" if calls else "3.1"
        assert url.endswith(f"/models/gemini-{expected}-flash-lite:generateContent")
        assert kwargs["headers"]["x-goog-api-key"] == "synthetic"
        calls.append(url)
        if len(calls) == 1:
            if status == "timeout":
                raise httpx.ReadTimeout("synthetic timeout")
            return httpx.Response(
                status, text="private diagnostic", request=httpx.Request("POST", url)
            )
        result = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "functionCall": {
                                    "name": "food_request",
                                    "args": {"action": "add"},
                                }
                            }
                        ]
                    }
                }
            ],
            "usageMetadata": {"totalTokenCount": 101},
        }
        return httpx.Response(200, json=result, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", respond)
    for status in (400, 403, 404, 429, 503, "timeout"):
        calls.clear()
        _, usage = asyncio.run(intent.interpret("Order pizza"))
        if status in (503, "timeout"):
            assert len(calls) == 2
            assert usage == {"provider": "gemini-3.5-flash-lite", "tokens": 101}
        else:
            assert len(calls) == 1 and usage["provider"] == "rules-fallback"
            assert "private" not in usage["reason"]


def test_yes_after_cart_add_does_not_checkout():
    from app.genie import shopping

    state = {"pending": {"step": None, "id": "stale"}}
    cart = {
        "total_inr": 200,
        "budget_inr": 500,
        "eta_minutes": 20,
        "items": [{"dish": {"restaurant": "Cafe", "name": "Pizza"}, "quantity": 1}],
    }
    assert "anything else" in shopping(state, cart)

    async def forbidden(*args, **kwargs):
        raise AssertionError("Shopping must not execute an approval")

    assert "add" in asyncio.run(decide("yes", state, forbidden, {}))
    assert "no active" in asyncio.run(decide("yes", state, forbidden, {}))
    shopping(state, cart)

    async def only_preview(name, **kwargs):
        assert name == "preview_order"
        return {"cart": cart, "confirmation_id": "new", "required_approval": None}

    assert "Place this order" in asyncio.run(decide("no", state, only_preview, {}))
    assert state["pending"]["id"] == "new"


def test_tool_details_are_never_forwarded():
    from app.genie import safe_failure

    for name in ["place_order", "search_restaurants", "add_to_cart"]:
        for reason in ["Traceback: internal", "allergen: internal", "limit: internal"]:
            assert "internal" not in safe_failure(name, reason)


def test_surprise_keeps_limits_and_never_adds():
    state = {}

    async def tools(name, **params):
        if name == "view_cart":
            return {
                "items": [],
                "total_inr": 0,
                "budget_inr": 500,
                "max_total_inr": 250,
            }
        assert name == "search_restaurants"
        return {
            "restaurants": [
                {
                    "dishes": [
                        {
                            "id": str(price),
                            "name": "Pizza",
                            "cuisine": "Italian",
                            "price_inr": price,
                            "rating": 4.5,
                            "eta_minutes": 18,
                            "restaurant": "Cafe",
                        }
                        for price in (199, 229, 299)
                    ]
                }
            ]
        }

    first = asyncio.run(decide("Surprise me", state, tools, {}))
    second = asyncio.run(decide("Surprise me", state, tools, {}))
    assert "₹199" in first and "₹229" in second
    assert len(state["options"]) == 2
    assert not state.get("pending")
