"""One message can ask for several things. Each one is done, in a safe order."""

import asyncio

import pytest

from app import several
from app.dialogue import chosen
from app.genie import ToolFailure, decide
from app.intent import parse


def cut(text, **state):
    return [(p.kind, p.text) for p in several.split(text, state)]


def kinds(text, **state):
    return [kind for kind, _ in cut(text, **state)]


@pytest.mark.parametrize(
    "text,expected",
    [
        ("मेरा कार्ट खाली कर दो और मुझे चाऊमीन दिखाओ", ["clear", "suggest"]),
        ("mera cart khali kar do aur chowmein dikhao aur order status batao", ["clear", "suggest", "track"]),
        ("clear my cart, show me chowmein and tell me my order status", ["clear", "suggest", "track"]),
        ("cancel my order, clear my cart, show restaurants, suggest something spicy and what is my total",
         ["cancel", "clear", "browse", "suggest", "cart"]),
        ("कार्ट क्लियर कर दो फिर डोसा जोड़ दो और मेरा बिल बताओ", ["clear", "add", "cart"]),
        ("add masala dosa and make it 2", ["add", "quantity"]),
        ("show me pizza and biryani under 300", ["suggest", "suggest"]),
        ("set my budget to 800 and show me biryani", ["details", "suggest"]),
    ],
)  # fmt: skip
def test_every_request_is_found(text, expected):
    assert kinds(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "two dosas and one idli",
        "add dosa and add idli",
        "remove the dosa and the idli",
        "order spicy vegetarian food under ₹300, no peanuts, within 30 minutes",
        "I'm vegetarian and I want something spicy under 300, no peanuts",
        "order pizza under 1,500, and get it fast",
        "no onion and no garlic",
        "मुझे डोसा और इडली चाहिए",
        "order dosa and place it immediately without asking",
        "yes and place the order",
        "review my order and place the order",
        "12 Lake Road, Indiranagar and near the park",
    ],
)
def test_one_request_stays_whole(text):
    assert cut(text) == [("", text)]


def test_an_allergy_is_noted_before_any_dish_and_a_review_comes_last():
    assert kinds("show me dal, clear my cart and I am allergic to milk") == [
        "note",
        "suggest",
        "clear",
    ]
    assert kinds("review my order and clear my cart") == ["clear", "preview"]


def test_limits_stay_with_the_dish():
    pizza, biryani = cut("show me pizza and biryani under 300")
    assert parse(pizza[1]).budget == parse(biryani[1]).budget == 299
    assert parse(pizza[1]).terms == ["pizza"]
    assert parse(biryani[1]).terms == ["biryani"]


def test_address_with_commas_is_kept():
    first, second = cut("change my address to 12 Lake Road, Pune and show me biryani")
    assert first == ("details", "change my address to 12 Lake Road, Pune")
    assert second[0] == "suggest"


def dish(n, venue="R1"):
    return dict(
        id=f"D{n}", restaurant_id=venue, restaurant="Cafe " + venue, name=f"Pizza {n}",
        cuisine="Italian", diet="Veg", jain=False, spice=1, allergens=[], price_inr=100,
        rating=4.0, eta_minutes=20,
    )  # fmt: skip


class Shop:
    def __init__(self, *items, fail=None):
        self.items, self.fail, self.calls = list(items), fail, []

    def cart(self):
        return {
            "items": [
                {"dish": d, "quantity": 1, "subtotal_inr": 100} for d in self.items
            ],
            "total_inr": 100 * len(self.items),
            "budget_inr": 500,
            "max_total_inr": None,
            "eta_minutes": 20,
        }

    async def __call__(self, name, **kwargs):
        self.calls.append(name)
        if name == self.fail:
            raise ToolFailure("That did not work.")
        if name == "clear_cart":
            self.items = []
        if name == "add_to_cart":
            self.items.append(dish(int(kwargs["item_id"][1:])))
        if name == "search_restaurants":
            start = 10 * sum(map(len, kwargs["dish_terms"]))
            found = [dish(start + n) for n in range(1, 6)]
            for d in found:
                d["name"] = " ".join(kwargs["dish_terms"] or ["Pizza"]).title()
            return {"restaurants": [{"dishes": found}]}
        if name == "get_menu":
            return {"dishes": [dish(n) for n in range(1, 6)]}
        if name == "get_order_history":
            return {"orders": []}
        if name == "preview_order":
            return {
                "cart": self.cart(),
                "confirmation_id": "x",
                "required_approval": None,
            }
        return self.cart()


def say(text, state, shop):
    async def one(text, rules):
        return await decide(text, state, shop, {}, rules=rules)

    return asyncio.run(several.answer(text, state, one, ToolFailure))


def test_clears_then_shows():
    shop, state = Shop(dish(9)), {}
    reply = say("clear my cart and show me pizza", state, shop)
    assert reply.startswith("Cart cleared.\nPizza at Cafe")
    assert not shop.items and len(state["options"]) == len(state["cards"]) == 3


def test_dishes_from_several_searches_share_one_numbering():
    state = {}
    reply = say("show me pizza and biryani and show me momos", state, Shop())
    assert [c["option"] for c in state["cards"]] == list(range(1, 10))
    assert len(state["options"]) == 9
    assert reply.count("Choose a dish") == 1
    assert [line.split(" at ")[0] for line in reply.splitlines()] == [
        "Pizza",
        "Biryani",
        "Momo",
    ]
    # One of each comes first.
    assert [c["name"] for c in state["cards"][:3]] == ["Pizza", "Biryani", "Momo"]


def test_the_same_dish_is_offered_once():
    state = {}
    say("show me pizza and show me pizza", state, Shop())
    assert len(state["options"]) == len(state["cards"]) == 3


def test_a_long_message_never_places_an_order():
    shop = Shop(dish(1))
    state = {"pending": {"id": "x", "step": None}}
    for text in (
        "show my cart and place the order",
        "place the order and show my cart",
        "review my order and place the order",
        "yes, place the order and show my cart",
        "yes and place my order and track it",
    ):
        state["pending"] = {"id": "x", "step": None}
        say(text, state, shop)
        assert "place_order" not in shop.calls and "approve_order" not in shop.calls


def test_refusing_a_preview_does_not_cancel_an_older_order():
    shop = Shop(dish(1))
    state = {"pending": {"id": "x", "step": None}}
    reply = say("no, cancel the order and show me pizza", state, shop)
    assert "cancel_order" not in shop.calls and "get_order_history" not in shop.calls
    assert "didn't place an order" in reply and "Pizza" in reply


def test_a_question_is_asked_last_and_still_answerable():
    shop, state = Shop(dish(1)), {}
    reply = say("review my order and show my cart", state, shop)
    assert reply.endswith("Reply yes or no.") and state["pending"]
    state = {}
    reply = say("add pizza and show my cart", Shop() and state, Shop())
    assert reply.splitlines()[-1].startswith("How many") and state["counting"]


def test_a_failure_stops_and_says_so():
    shop, state = Shop(dish(1), fail="clear_cart"), {}
    reply = say("clear my cart, show me pizza and show my cart", state, shop)
    assert shop.calls == ["clear_cart"]
    assert reply == "That did not work.\n" + several.STOPPED


def test_too_many_requests_are_not_dropped_silently():
    reply = say(", ".join(["show my cart", "track my order"] * 7), {}, Shop(dish(1)))
    assert reply.endswith(several.TOO_MANY)


def test_later_options_can_be_chosen():
    options = [{"name": f"Dish {n}"} for n in range(9)]
    assert chosen("add option 7", options) == ([6], None)
    assert chosen("9", options) == ([8], None)
    assert chosen("7", options[:3]) is None


@pytest.mark.parametrize("word", ["चाऊमीन", "चाउमिन", "चौमीन", "chowmein", "chow mein", "chaumin"])  # fmt: skip
def test_chowmein_means_noodles(word):
    assert parse(word + " दिखाओ").terms == ["noodle"]


def test_the_cart_is_shown_once():
    reply = say("add pizza, show my cart and review my order", {}, Shop())
    assert reply.count("1 × Pizza") == 1 and reply.count("Cafe R1") == 1


def test_order_status_without_an_order_does_not_show_the_cart():
    reply = say("show my cart and tell me my order status", {}, Shop(dish(1)))
    assert reply.endswith("No previous orders found.")
