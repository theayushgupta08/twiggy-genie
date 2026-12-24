"""An allergy box takes whatever people type. "None" must not block every dish."""

from types import SimpleNamespace

import pytest

from app import dialogue, safety
from app.identity import Profile


def saved(*allergens):
    return Profile(diet="nonveg", city="Pune", budget=500, allergens=allergens)


def dish(*allergens):
    return SimpleNamespace(
        id="D0001",
        restaurant_id="R001",
        city="Pune",
        is_open=True,
        diet="Veg",
        jain=False,
        allergens=list(allergens),
    )


@pytest.mark.parametrize(
    "words", ["none", "None", "No", "N/A", "nil", "no allergies", "-", "कोई नहीं"]
)
def test_no_allergies_in_words(words):
    assert saved(words).allergens == []
    # Rows saved before this rule are read the same way, without a migration.
    old = SimpleNamespace(city="Pune", diet="nonveg", allergens=[words])
    assert safety.problems([dish("milk")], old) == []


@pytest.mark.parametrize(
    "typed,names",
    [
        ("peanuts, dairy", ["milk", "peanut"]),
        ("Soy and eggs", ["egg", "soy"]),
        ("peanut allergy", ["peanut"]),
        ("none, peanuts", ["peanut"]),
        ("tree_nut/gluten", ["tree nuts", "wheat"]),
    ],
)
def test_several_in_one_entry(typed, names):
    assert saved(typed).allergens == names
    old = SimpleNamespace(city="Pune", diet="nonveg", allergens=[typed])
    assert safety.problems([dish()], old) == []
    for name in names:
        label = "cashew" if name == "tree nuts" else name
        assert safety.problems([dish(label)], old)


def test_an_unlabelled_allergy_still_blocks_and_says_which():
    person = saved("mushroom", "none", "milk")
    assert person.allergens == ["milk", "mushroom"]
    (problem,) = safety.problems([dish()], person)
    assert "mushroom" in problem and "milk" not in problem
    assert "mushroom" in dialogue.saved_unlabelled(safety.unlabelled(person.allergens))
