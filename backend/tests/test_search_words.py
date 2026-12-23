"""Assistants search in their own words. A kind of food must not come back empty."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import catalogue, mcp_server


def dish(id, name, cuisine, allergens=()):
    return catalogue.MenuItem(
        id=id,
        name=name,
        rating=4,
        restaurant_id={"Desserts": "R001", "Chinese": "R002", "Biryani": "R003"}[
            cuisine
        ],
        diet="Veg",
        jain=False,
        spice=2,
        price_inr=100,
        prep_minutes=10,
        photo="curry",
        allergens=list(allergens),
        restaurant="Corner Kitchen",
        restaurant_rating=4,
        city="Pune",
        cuisine=cuisine,
        is_open=True,
        distance_km=1,
        eta_minutes=13,
    )


MENU = [
    dish("D0001", "Gulab Jamun", "Desserts", ["dairy"]),
    dish("D0002", "Fruit Bowl", "Desserts"),
    dish("D0003", "Veg Noodles", "Chinese", ["soy"]),
    dish("D0004", "Paneer Tikka", "Biryani", ["dairy"]),
]


@pytest.fixture
def find(monkeypatch):
    def fake(filters):
        q, cuisine = filters.q.casefold(), filters.cuisine.casefold()
        found = [
            d
            for d in MENU
            if (q in d.name.casefold() or q in d.restaurant.casefold())
            and cuisine in {"", d.cuisine.casefold()}
        ]
        return SimpleNamespace(dishes=found)

    monkeypatch.setattr(catalogue, "catalogue", fake)

    def run(allergens=(), **params):
        user = SimpleNamespace(city="Pune", diet="veg", allergens=list(allergens))
        user.model_copy = lambda update: SimpleNamespace(**{**vars(user), **update})
        result = mcp_server.search(user, mcp_server.Find(**params))
        return [d.id for r in result.restaurants for d in r.dishes], result.note

    return run


@pytest.mark.parametrize("words", ["dessert", "Desserts", "sweets", "dessert dishes"])
def test_kind_of_food_as_search_words(find, words):
    assert find(q=words)[0] == ["D0001", "D0002"]


@pytest.mark.parametrize("words", ["chinese", "Chinese food", "indo-chinese"])
def test_chinese(find, words):
    found, note = find(q=words)
    assert found == ["D0003"] and "Chinese" in note


def test_cuisine_spelling(find):
    assert find(cuisine="dessert") == (["D0001", "D0002"], "")


def test_allergies_still_apply(find):
    assert find(q="dessert", allergens=["dairy"])[0] == ["D0002"]
    assert find(q="dessert", exclude_allergens=["milk"])[0] == ["D0002"]
    found, note = find(q="chinese", allergens=["soy"])
    assert not found and "Never drop an allergy" in note


def test_a_dish_is_found_by_name_without_a_note(find):
    assert find(q="noodles") == (["D0003"], "")


@pytest.mark.parametrize("words", ["paneer biryani", "chicken biryani", "unicorn"])
def test_a_missing_dish_is_not_replaced(find, words):
    found, note = find(q=words)
    assert not found and "Nothing in Pune" in note


def test_two_different_cuisines_do_not_override(find):
    assert not find(q="dessert", cuisine="Chinese")[0]


def test_cuisines_match_the_supplied_data():
    source = Path(mcp_server.__file__).with_name("v1") / "restaurants.json"
    listed = {r["cuisine"] for r in json.loads(source.read_text())}
    assert listed == set(mcp_server.CUISINES)
