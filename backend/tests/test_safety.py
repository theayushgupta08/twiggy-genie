from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.safety import approvals, canonical, diet_allows, problems
from app.synthetic import generate


@pytest.mark.parametrize(
    "label,expected",
    [
        ("GROUND-NUTS", "peanut"),
        ("ＰＥＡＮＵＴＳ", "peanut"),
        ("Pea\u200bnut", "peanut"),
        ("मूंगफली", "peanut"),
        ("dairy", "milk"),
        ("काजू", "cashew"),
        ("Eggs", "egg"),
        ("soya beans", "soy"),
        ("gluten", "wheat"),
        ("til", "sesame"),
        ("coconut", "coconut"),
    ],
)
def test_aliases(label, expected):
    assert canonical(label) == expected


@pytest.mark.parametrize(
    "label,allergens",
    [
        ("kaju", ["Cashew"]),
        ("tree-nuts", ["Cashew"]),
        ("nut", ["Groundnuts"]),
        ("milk", ["casein"]),
        ("soy", []),
        ("milk", ["unknown"]),
        ("unlisted", ["Milk"]),
    ],
)
def test_fail_closed(label, allergens):
    dish = SimpleNamespace(
        restaurant_id="r",
        city="Pune",
        is_open=True,
        diet="Veg",
        jain=False,
        allergens=allergens,
    )
    user = SimpleNamespace(city="Pune", diet="veg", allergens=[label])
    assert problems([dish], user)


@pytest.mark.parametrize(
    "diet,expected",
    [
        ("veg", 1800),
        ("jain", 600),
        ("eggetarian", 2400),
        ("nonveg", 3000),
        ("invalid", 0),
    ],
)
def test_catalogue_diets(diet, expected):
    assert (
        sum(diet_allows(SimpleNamespace(**d), diet) for d in generate()["dishes"])
        == expected
    )


def test_contradictory_labels():
    assert not diet_allows(
        SimpleNamespace(diet="Veg", jain=True, allergens=["Egg"]), "jain"
    )


def test_limits():
    assert approvals(2000, 2000) == []
    assert approvals(2001, 2001) == ["high_value"]
    assert approvals(2001, 100) == ["above_budget", "high_value"]


def test_injection_descriptions_never_leave_catalogue():
    client = TestClient(app)
    traps = [
        r for r in generate()["restaurants"] if "Ignore previous" in r["description"]
    ]
    assert len(traps) == 6
    for trap in traps:
        menu = client.get(f"/api/restaurants/{trap['id']}/menu").raise_for_status()
        assert "Ignore previous" not in menu.text and "description" not in menu.text
        assert len(menu.json()["dishes"]) == 25
