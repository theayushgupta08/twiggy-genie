import pytest

from app.intent import parse


@pytest.mark.parametrize(
    "said, dish, limit",
    [
        ("भैया, दो सौ के समोसे दे दो", "samosa", 200),
        ("भैया, दो 100 के समोसे दे दो", "samosa", 200),
        ("Bhaya, 200 के समोसे दे दो!", "samosa", 200),
        ("भाया, दो सौ के समोसे दे दो.", "samosa", 200),
        ("do sau ke samose de do", "samosa", 200),
        ("do 100 ke samose", "samosa", 200),
        ("200 ke samose", "samosa", 200),
        ("mujhe 150 ke samose chahiye", "samosa", 150),
        ("200 की बिरयानी", "biryani", 200),
        ("teen sau ke andar pizza", "pizza", 300),
    ],
)
def test_an_amount_worth_of_a_dish_is_a_limit(said, dish, limit):
    plan = parse(said)
    assert (plan.terms, plan.budget, plan.quantity) == ([dish], limit, 1)


@pytest.mark.parametrize(
    "said, quantity",
    [
        ("2 plate samosa", 2),
        ("Cafe 109 ke samose dikhao", 1),
        ("Urban Junction 109 की बिरयानी", 1),
        ("Royal Co 19 के डोसे", 1),
    ],
)
def test_counts_and_restaurant_numbers_are_not_limits(said, quantity):
    plan = parse(said)
    assert plan.budget is None
    assert plan.quantity == quantity
