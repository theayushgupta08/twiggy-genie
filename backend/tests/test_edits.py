"""Cart edits as people say them. Each phrase here once changed the wrong thing."""

import pytest

from app import dialogue
from app.intent import impossible_quantity, parse


@pytest.mark.parametrize(
    "text,delta,query",
    [
        ("remove one", -1, ""),
        ("remove 2 vada pav", -2, "vada"),
        ("ek hatao", -1, ""),
        ("do vada pav hata do", -2, "vada"),
        ("एक वड़ा पाव हटाओ", -1, "vada"),
        ("vada pav hatao", 0, "vada"),
        ("remove vada pav", 0, "vada"),
    ],
)
def test_removing(text, delta, query):
    plan = parse(text)
    assert (plan.action, plan.delta, plan.query) == ("remove", delta, query)


@pytest.mark.parametrize(
    "text,old,new",
    [
        ("rasmalai instead", [], ["rasmalai"]),
        ("no wait, make that rasmalai", [], ["rasmalai"]),
        ("swap it for rasmalai", [], ["rasmalai"]),
        ("swap dabeli for rasmalai", ["dabeli"], ["rasmalai"]),
        ("rasmalai instead of dabeli", ["dabeli"], ["rasmalai"]),
        ("swap paneer for something less spicy", ["paneer"], []),
    ],
)
def test_swapping(text, old, new):
    plan = parse(text)
    assert (plan.action, plan.terms, plan.swap_to) == ("swap", old, new)


def test_make_it_two_is_still_a_quantity():
    plan = parse("make it two")
    assert (plan.action, plan.quantity) == ("quantity", 2)


@pytest.mark.parametrize(
    "text",
    ["add -3 vada pav", "add 500 vada pav", "add 0 vada pav", "make it 0", "100 dosa"],
)
def test_impossible_quantities(text):
    assert impossible_quantity(text)


@pytest.mark.parametrize(
    "text",
    [
        "add 2 vada pav",
        "add vada pav under 500",
        "order 300 rupees paneer",
        "500 ke andar paneer",
        "make it under 300",
        "order paneer from Masala Express 107",
        "suggest biryani within 30 min and 250 rs",
    ],
)
def test_prices_and_names_are_not_quantities(text):
    assert not impossible_quantity(text)


def test_hinglish_two():
    assert parse("एक और").delta == 1
    assert parse("do vada pav").quantity == 2
    assert parse("do you have vada pav").quantity == 1


def test_questions_about_the_service():
    assert "no payment" in dialogue.service("pay by upi")
    assert "Mumbai" in dialogue.service("do you deliver to mumbai")
    assert dialogue.service("do you deliver biryani") == ""
