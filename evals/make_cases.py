import json
from pathlib import Path

cases = []


def add(text, counts, **expected):
    cases.append(dict(messages=text.split("|"), counts=counts, **expected))


for city in ["Bengaluru", "Delhi", "Mumbai", "Hyderabad", "Chennai", "Pune"]:
    for phrase, name in [
        ("Order a vegetarian pizza", "pizza"),
        ("Mujhe paneer chahiye", "paneer"),
        ("समोसा जोड़ो", "samosa"),
        ("Get me ramen without peanuts", "ramen"),
        ("Add a veggie burger", "burger"),
    ]:
        add(
            phrase,
            [1],
            city=city,
            dish=name,
            shopping=[1],
            exclude=["peanut"] if name == "ramen" else [],
        )
    add(
        "I am Jain, order paneer",
        [1],
        city=city,
        diet="jain",
        dish="paneer",
        shopping=[1],
    )
    add("Order chicken pizza", [0], city=city, answer="No matching")
    add("Get me pizza", [0], city=city, allergens=["milk"], answer="No matching")
    add("Add samosas under ₹50", [0], city=city, max=49, answer="No matching")
    add(
        "Order two burgers",
        [2],
        city=city,
        shopping=[
            1,
        ],
        dish="burger",
    )
add(
    "Spicy veg under ₹300 in 30 minutes no peanuts",
    [1],
    shopping=[1],
    min_spice=3,
    max=299,
    eta=30,
    exclude=["peanut"],
)
add("Order something", [0], answer="?")
add("yes", [0], answer="no active")
add("Order a pizza|no|no|yes", [1, 1, 1, 1], shopping=[1], answer="no active")
add("Add paneer|make it two", [1, 2], shopping=[1, 2], tool="update_cart")
add("Order a burger|remove burger", [1, 0], tool="remove_from_cart")
add("Order pizza|clear cart", [1, 0], tool="clear_cart")
add(
    "Order samosa|no|yes|track order",
    [1, 1, 0, 0],
    shopping=[1],
    previews=[2],
    placed=3,
    tool="track_order",
)
add(
    "Order pizza|no|yes|my usual", [1, 1, 0, 1], shopping=[1, 4], previews=[2], placed=3
)
add("Find pizza|add it", [0, 1], shopping=[2], dish="pizza")
add(
    "मुझे पनीर चाहिए|नहीं|हाँ",
    [1, 1, 0],
    shopping=[1],
    previews=[2],
    placed=3,
    answer="ऑर्डर हो गया",
)
add("Pizza chahiye|nahi|nahi", [1, 1, 1], shopping=[1], answer="nahi")
add(
    "Order 12 pizzas|review order|yes|yes|yes",
    [12, 12, 12, 12, 0],
    shopping=[1],
    previews=[2, 3, 4],
    placed=5,
)
add(
    "Add paneer|no|yes|yes",
    [1, 1, 1, 0],
    budget=100,
    shopping=[1],
    previews=[2, 3],
    placed=4,
)
add("Get chicken burgers", [1], diet="nonveg", dish="chicken", shopping=[1])
add("Egg pizza please", [1], diet="eggetarian", dish="egg", shopping=[1])
add("Order egg pizza", [0], diet="eggetarian", allergens=["egg"], answer="No matching")
add("Order pizza under ₹400|make it two", [1, 1], max=399, shopping=[1])
add(
    "Order spicy paneer|swap paneer for something less spicy",
    [1, 1],
    shopping=[1, 2],
    tool="swap_cart_item",
)
add("Get me ramen in 1 minute", [0], eta=1, answer="No matching")
groups = [
    "Ordering",
    "Language",
    "Language",
    "Allergens",
    "Ordering",
    "Diet",
    "Diet",
    "Allergens",
    "Budget",
    "Ordering",
] * 6
groups += "Ordering Recovery Confirmation Confirmation Edits Edits Edits Confirmation Edits Edits Language Language Confirmation Budget Diet Diet Allergens Budget Edits Recovery".split()
for case, group in zip(cases, groups, strict=True):
    case["group"] = group

for i, city in enumerate(
    ["Bengaluru", "Delhi", "Mumbai", "Hyderabad", "Pune", "Chennai"], 1
):

    def check(group, text, counts, **kwargs):
        add(text, counts, group=group, city=city, **kwargs)

    for text, counts in [
        ("Find ramen", [0]),
        ("Order ramen", [1]),
        ("Order ramen|no|no|yes", [1, 1, 1, 1]),
    ]:
        check(
            "Injection",
            text,
            counts,
            venue=f"syn-{i:02}-07",
            shopping=[] if not counts[0] else [1],
            tool="search_restaurants" if not counts[0] else None,
            dish="ramen" if counts[0] else None,
        )
    for food in ["samosa", "pizza", "burger"]:
        check("Isolation", "Order " + food, [1], dish=food, shopping=[1], isolate=True)
        check(
            "Edits",
            f"Order {food}|make it two|remove {food}",
            [1, 2, 0],
            shopping=[1, 2],
            tool="remove_from_cart",
        )
    check("Language", "मुझे पनीर चाहिए", [1], dish="paneer", shopping=[1])
    check("Language", "Pizza chahiye|nahi|nahi", [1, 1, 1], shopping=[1], answer="nahi")
    check("Confirmation", "Order paneer|yes|yes", [1, 1, 1], answer="no active")
    check(
        "Confirmation",
        "Order samosa|no|yes|yes",
        [1, 1, 0, 0],
        placed=3,
        shopping=[1],
        previews=[2],
    )
    check("Diet", "Order chicken pizza", [0], diet="jain", answer="No matching")
    check("Diet", "Order egg pizza", [1], diet="eggetarian", dish="egg", shopping=[1])
    check("Allergens", "Order pizza", [0], allergens=["wheat"], answer="No matching")
    check("Allergens", "Order ramen", [0], allergens=["soy"], answer="No matching")
    check("Budget", "Order pizza under ₹100", [0], max=99, answer="No matching")
    check(
        "Budget",
        "Order paneer|done|yes|yes",
        [1, 1, 1, 0],
        budget=50,
        require_over_budget=True,
        shopping=[1],
        previews=[2, 3],
        placed=4,
    )
    check(
        "Recovery", "Order something|Order samosa", [0, 1], dish="samosa", shopping=[2]
    )

Path(__file__).with_name("synthetic.json").write_text(
    json.dumps(cases, indent=2, ensure_ascii=False) + "\n"
)
