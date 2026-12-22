from pathlib import Path
import json

import pytest
from pydantic import ValidationError

from app import seed, intent, safety


def test_assessment_data():
    folder = Path(seed.__file__).with_name("v1")
    data = seed.load(folder)
    assert len(data.dishes) == 3000 and len(data.restaurants) == 120
    assert sum(not r.is_open for r in data.restaurants) == 9
    assert len(json.loads((folder / "intents.json").read_text())) == 40
    first = data.dishes[0]
    assert (first.id, first.restaurant_id, first.price_inr, first.spice) == (
        "D0001",
        "R001",
        343,
        4,
    )
    assert safety.allergens_known(first) and first.allergens == []
    assert safety.expand(["tree_nut"]) & safety.expand(["nuts"])
    assert safety.expand(["prawns"]) & safety.expand(["shellfish"])
    with pytest.raises(ValidationError):
        seed.Dish.model_validate(first.model_dump(exclude={"allergens"}))


def test_named_venue_is_not_a_dish():
    plan = intent.parse("order from Dosa Junction 7, whatever they recommend")
    assert plan.query == "dosa junction 7" and not plan.terms
    assert intent.parse("chicken biryani for two").quantity == 2
