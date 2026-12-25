"""Mishearings are corrected, and a correction can never loosen a rule or give consent."""

import pytest

from app import dialogue, heard
from app.intent import parse


@pytest.mark.parametrize(
    ("said", "action"),
    [
        ("show my card", "cart"),
        ("what's in my card", "cart"),
        ("clear the card", "clear"),
        ("clear my cat", "clear"),
        ("कार्ड दिखाओ", "cart"),
        ("कार्ड खाली करो", "clear"),
        ("remove idli from the card", "remove"),
        # Naming the cart must not hide the dish.
        ("add idli to my card", "add"),
        ("add idli to my cart", "add"),
    ],
)
def test_card_means_cart(said, action):
    assert parse(heard.cart(said)).action == action


@pytest.mark.parametrize("said", ["pay with credit card", "debit card", "gift card"])
def test_a_payment_card_stays_a_card(said):
    assert heard.cart(said) == said


@pytest.mark.parametrize(
    ("said", "name"),
    [
        ("add masala dosha", "masala dosa"),
        ("add panic puri", "pani puri"),
        ("add two idly sambar", "idli sambar"),
        ("i want fried rise", "fried rice"),
        ("add biriyani", "biryani"),
        ("add chicken by riyani", "chicken biryani"),
    ],
)
def test_misheard_dishes(said, name):
    text, _, found = heard.dish(said)
    assert found == name and name in text


@pytest.mark.parametrize(
    "said",
    [
        "add masala dosa",
        "suggest something spicy",
        "a good price",
        "add garlic naan",
        "find me a nice dinner",
        # What a person rules out must be read exactly as it was said.
        "no penut please",
        "anything without panner",
        "i am allergic to egs",
    ],
)
def test_nothing_is_guessed(said):
    assert heard.dish(said) is None


def test_an_unknown_name_is_not_swapped_for_a_known_one():
    assert heard.unfamiliar("add paneer lababdar")
    assert not heard.unfamiliar("add paneer tikka")
    # A description is not part of the name.
    for said in ("add a veggie burger", "order a crispy masala dosa", "add extra rice"):
        assert not heard.unfamiliar(said)
    assert not heard.unfamiliar("add three masala dosa to my cart")


@pytest.mark.parametrize("said", ["yep", "yas", "place odor", "conform", "card", "ok"])
def test_a_correction_is_never_consent(said):
    meant = heard.cart(said)
    found = heard.dish(meant)
    phrase = found[0] if found else meant
    if said != "yep":
        assert phrase not in dialogue.YES | dialogue.PLACE


@pytest.mark.parametrize(
    ("said", "number"),
    [
        ("2", 2),
        ("to", 2),
        ("for", 4),
        ("just one", 1),
        ("दो", 2),
        ("तीन प्लेट", 3),
        ("बस एक", 1),
        ("a couple", 2),
        ("make it 5 please", 5),
        ("100", 100),
        ("yes", None),
        ("add vada pav", None),
        ("under 300", None),
        ("no", None),
    ],
)
def test_quantity_replies(said, number):
    assert heard.count(said) == number


@pytest.mark.parametrize(
    ("said", "action"),
    [
        ("show menu of Tadka Junction 29", "venue"),
        ("is Dosa Cafe open", "venue"),
        ("तड़का जंक्शन का मेन्यू दिखाओ", "venue"),
        ("add masala dosa from tadka junction 29", "add"),
        ("chinese restaurants", "browse"),
        ("my orders", "orders"),
        ("मेरे पुराने ऑर्डर दिखाओ", "orders"),
        ("track my orders", "track"),
        ("reorder my last order", "usual"),
    ],
)
def test_restaurants_and_orders(said, action):
    assert parse(said).action == action
