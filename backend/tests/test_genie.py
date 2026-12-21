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
