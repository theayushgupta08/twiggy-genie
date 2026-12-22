"""Conversation rules that sit between the parser and the commerce tools.

Nothing here can place an order. The word lists decide what counts as consent, and
restrictions stated in chat are remembered until the conversation ends.
"""

import re

from . import intent, safety

# An answer to "Reply yes or no". Every entry must be unambiguous on its own.
YES = {
    "yes",
    "yes please",
    "yep",
    "yeah",
    "sure",
    "confirm",
    "go ahead",
    "haan",
    "han",
    "haan ji",
    "ji haan",
    "हाँ",
    "हां",
    "जी हाँ",
    "जी हां",
}
# Names the final step. It never stands in for a budget or high-value approval.
PLACE = {
    "place order",
    "place it",
    "place my order",
    "place the order",
    "place this order",
    "confirm order",
    "confirm my order",
    "order kar do",
    "ऑर्डर कर दो",
}
UNCLEAR = {"ok", "okay", "k", "hmm", "fine", "maybe", "theek hai", "ठीक है"}
DECLINE = re.compile(
    r"^(?:(?:actually|wait|oh)\W+)?(?:no|nope|cancel|stop|don'?t|do not|not now|nahi|mat|नहीं|रद्द)\b"
    r"(?!.*\b(?:make|add|swap|change|instead|remove)\b)"
)
REVIEW = {
    "review my order",
    "review order",
    "checkout",
    "check out",
    "done",
    "i'm done",
    "that's all",
    "bas",
    "बस",
    "ऑर्डर दिखाओ",
}
SMALLTALK = re.compile(
    r"^(?:hi+|hello|hey|namaste|नमस्ते|thanks?|thank you|shukriya|धन्यवाद|help|"
    r"(?:hi |hey )?(?:what|how) (?:can|do) (?:you|i|this).*(?:do|help|work|order|use))"
    r"(?: genie| there)?$"
)
QUESTION = re.compile(
    r"^(?:is (?:it|this|that)|does (?:it|this|that)|what(?:'s| is) in (?:it|this|that)|"
    r"how (?:spicy|long)|when will (?:it|this)|(?:any )?(?:allergens?|ingredients?)$)\b"
)
HELP = (
    "I find dishes that fit your diet, allergies, budget and delivery time, and I ask before ordering. "
    "Try “spicy veg under ₹300 in 30 minutes”, “cancel my order” or “where is my order”. What would you like?"
)
LABELS = {"veg": "vegetarian", "jain": "Jain", "vegan": "vegan"}


def reset(state):
    """Start a new order. A person's allergies outlive the cart they were stated for."""
    kept = {k: state[k] for k in ("exclude", "diet", "language") if k in state}
    state.clear()
    state.update(kept)


def remember(state, plan):
    blocked = safety.expand(plan.exclude) | set(state.get("exclude", []))
    if plan.diet:
        state["diet"] = plan.diet
        if plan.diet == "vegan":
            blocked |= {"milk", "egg"}
    if blocked:
        state["exclude"] = sorted(blocked)
    claimed = state.get("diet")
    if plan.action in {"add", "suggest", "swap", "usual"} and claimed:
        plan.veg = True
        plan.jain |= claimed == "jain"


def rejects(state, dish):
    """The reason this dish breaks something the person said, or an empty string."""
    blocked = set(state.get("exclude", []))
    if blocked:
        listed = safety.expand(dish.get("allergens", []))
        if clash := blocked & listed:
            return "contains " + ", ".join(sorted(clash))
        if not safety.allergens_known(dish) or blocked - safety.ALIASES.keys():
            return "has allergen information I can't verify"
    claimed = state.get("diet")
    if claimed and dish.get("diet") != "Veg":
        return f"isn't {LABELS[claimed]}"
    if claimed == "jain" and not dish.get("jain"):
        return "isn't marked Jain"
    return ""


def conflict(state, lines):
    for line in lines:
        if reason := rejects(state, line["dish"]):
            name = line["dish"]["name"]
            return f"{name} {reason}, and you asked me to avoid that. Say “remove {name}” or “clear cart” before checkout."
    return ""


def unverifiable(names):
    listed = ", ".join(names)
    return (
        f"The menu doesn't label {listed}, so I can't confirm that any dish is safe for you. "
        "Please ask the restaurant directly. If I misheard, start a new chat. Did you mean a different allergy?"
    )


def acknowledge(state):
    unknown = sorted(set(state.get("exclude", [])) - safety.ALIASES.keys())
    if unknown:
        return unverifiable(unknown)
    rules = []
    if claimed := state.get("diet"):
        rules.append(f"keep to {LABELS[claimed]} dishes")
    if blocked := state.get("exclude"):
        rules.append("avoid " + ", ".join(blocked))
    if not rules:
        return "Which dish, cuisine or spice level would you like?"
    return (
        f"Noted. I'll {' and '.join(rules)} in this chat. "
        "Save it in Profile to apply it everywhere. What would you like?"
    )


def caution(plan):
    if not plan.unlabelled:
        return ""
    return f" The menu doesn't list {' or '.join(plan.unlabelled)}, so check with the restaurant."


async def describe(state, call):
    """Answer a question about the current dish from structured menu fields."""
    lines = (await call("view_cart"))["items"]
    dishes = [line["dish"] for line in lines]
    if len(dishes) > 1:
        dishes = [d for d in dishes if d["id"] == state.get("last_item")] or dishes
    if not dishes:
        return ""
    return "\n".join(
        f"{d['name']}: {d['diet']}, spice {d['spice']}/5, about {d['eta_minutes']} min. "
        + (
            "Contains " + ", ".join(d["allergens"]) + "."
            if d["allergens"]
            else "No listed allergens."
        )
        for d in dishes
    )


async def add_together(text, plan, state, cart, args, eligible, call):
    """Handle "two dosas and one idli": every dish from one restaurant, or none."""
    parts = [
        intent.parse(part)
        for part in re.split(r"\s*(?:,|&|\+|\band\b|\bplus\b|\baur\b|और)\s*", text)
    ]
    parts = [p for p in parts if p.terms]
    if len(parts) < 2 or len(parts) > 5:
        return None
    shared = {k: v for k, v in args.items() if k not in {"q", "dish_terms"}}
    menus = []
    for part in parts:
        search = {**shared, "dish_terms": part.terms}
        if cart["items"]:
            rid = cart["items"][0]["dish"]["restaurant_id"]
            found = (await call("get_menu", restaurant_id=rid, **search))["dishes"]
        else:
            result = await call(
                "search_restaurants", **search, limit=20, max_price=plan.budget
            )
            found = [d for r in result["restaurants"] for d in r["dishes"]]
        by_venue = {}
        for dish in eligible(found, True):
            best = by_venue.get(dish["restaurant_id"])
            if not best or dish["price_inr"] < best["price_inr"]:
                by_venue[dish["restaurant_id"]] = dish
        menus.append(by_venue)
    cap = plan.budget or cart["max_total_inr"]
    choices = []
    for rid in set.intersection(*(set(m) for m in menus)):
        dishes = [m[rid] for m in menus]
        cost = sum(d["price_inr"] * p.quantity for d, p in zip(dishes, parts))
        if not cap or cart["total_inr"] + cost <= cap:
            choices.append((max(d["eta_minutes"] for d in dishes), cost, rid, dishes))
    if not choices:
        return "No matching restaurant has all of those dishes within your limits. Which one should I start with?"
    for dish, part in zip(min(choices, key=lambda c: c[:3])[3], parts):
        cart = await call(
            "add_to_cart",
            item_id=dish["id"],
            quantity=part.quantity,
            max_total_inr=plan.budget,
        )
        state["last_item"] = dish["id"]
    return cart
