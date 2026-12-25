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
    r"^(?:hi+|hello|hey|namaste|नमस्ते|नमस्कार|हेलो|हैलो|हाय|शुक्रिया|थैंक यू|मदद(?: करो| चाहिए)?|हेल्प|(?:तुम |आप )?क्या(?:-| )?(?:क्या )?कर सकते (?:हो|हैं)|(?:kya|tum kya|aap kya) kar sakte (?:ho|hain)|thanks?|thank you|shukriya|धन्यवाद|help|"
    r"(?:hi |hey )?(?:what|how) (?:can|do) (?:you|i|this).*(?:do|help|work|order|use))"
    r"(?: genie| there)?$"
)
QUESTION = re.compile(
    r"^(?:is (?:it|this|that)|does (?:it|this|that)|what(?:'s| is) in (?:it|this|that)|"
    r"how (?:spicy|long)|when will (?:it|this)|(?:any )?(?:allergens?|ingredients?)$)\b"
)
# "Add it" said the way people say it, including "card" misheard for "cart".
ADD_IT = re.compile(
    r"^(?:(?:please|yes|yeah|ok|okay|haan|sure|can you|could you|just)[ ,]+)*"
    r"(?:(?:add|order|get|take) (?:it|this|that)(?: one)?|(?:add|isko add) kar(?:o| do)|जोड़ो|जोड़ दो)"
    r"(?: (?:to|in|into) (?:my |the )?(?:cart|card|basket))?(?: please)?$"
)
# A request for ideas with no dish in it. "Order something" still gets a question.
OPEN_ENDED = re.compile(
    r"\b(?:suggest|recommend|craving|hungry|bhook\w*|what should i (?:eat|have)|"
    r"something for (?:breakfast|lunch|dinner))\b|भूख"
)
MORE = re.compile(
    r"^(?:please |can you |could you )*(?:(?:show|suggest|give|find|recommend)(?: me)? )?"
    r"(?:something else|(?:some )?(?:other|more|different) (?:options?|dishes|choices|suggestions)|more|"
    r"kuch aur(?: dikhao| batao)?|aur dikhao|और (?:दिखाओ|बताओ|ऑप्शन)|दूसरे (?:दिखाओ|ऑप्शन|विकल्प)(?: दिखाओ)?|कुछ और(?: दिखाओ)?)(?: please)?$"
)
ORDINALS = {
    1: r"1st|first|pehl[aei]|पहल[ाेी]",
    2: r"2nd|second|d(?:oo|u)sr[aei]|दूसर[ाेी]",
    3: r"3rd|third|t(?:ee|i)sr[aei]|तीसर[ाेी]",
    4: r"4th|fourth|chauth[aei]|चौथ[ाेी]",
    5: r"5th|fifth|paanchv[aei]|पांचव[ाेी]|पाँचव[ाेी]",
    6: r"6th|sixth|छठ[ाेी]",
    7: r"7th|seventh|सातव[ाेी]",
    8: r"8th|eighth|आठव[ाेी]",
    9: r"9th|ninth|नौव[ाेी]",
}
NUMERALS = {
    1: "1|one|ek|एक",
    2: "2|two|do|दो",
    3: "3|three|teen|तीन",
    4: "4|four|चार",
    5: "5|five|पांच|पाँच",
    6: "6|six|छह|छः",
    7: "7|seven|सात",
    8: "8|eight|आठ",
    9: "9|nine|नौ",
}
NOT_A_CHOICE = re.compile(
    r"\b(?:don'?t|not|no|without|remove|delete|cancel|instead|except|other|different|allerg\w*|"
    r"is|are|does|what|why|how|which|tell|compare|show|suggest|under|below|less|cheaper|nahi|mat|hatao)\b|\?|नहीं|हटा"
)
SIZES = {"regular", "large", "special", "combo", "half", "full", "small", "medium"}


def words(text):
    return re.findall(r"[^\W_]+", text.casefold())


def chosen(phrase, options):
    """Which shown dishes a reply picks: (indexes, quantity). None if it picks nothing.

    Reads positions ("option one", "the second one", "pehla wala") and shown names.
    Index 9 stands for a position when there is no such option.
    """
    if NOT_A_CHOICE.search(phrase):
        return None
    many = re.search(r"\b(\d{1,2}|two|three|four|five)\s+(?:plates? )?of\b", phrase)
    quantity = intent.count(many[1]) if many else None
    rest = phrase.replace(many[0], " ") if many else phrase
    label = r"(?:options?|number|choice|dish|item|विकल्प)"
    picks = []
    for number, ordinal in ORDINALS.items():
        if number > max(5, len(options)):
            break
        numeral = NUMERALS[number]
        if (
            re.search(rf"{label}\s*(?:no\.?\s*)?(?:{numeral})(?!\w)", rest)
            or re.search(rf"{label}\s.*(?:and|&|aur|और)\s+(?:{numeral})(?!\w)", rest)
            or re.search(rf"(?<!\w)(?:{ordinal})(?!\w)", rest)
            or re.fullmatch(rf"(?:the |add )?(?:{numeral})", rest.strip())
        ):
            picks.append(number - 1)
    said = set(words(rest))
    if picks:
        # "First add a pizza" names something else, so it is not a position.
        terms = intent.parse(rest).terms
        shown = " ".join(o["name"].casefold() for o in options)
        if any(term not in shown for term in terms):
            return None
        return [p if p < len(options) else 9 for p in picks], quantity
    if re.search(r"\b(?:both|all|dono)\b", rest) and 1 < len(options) <= 3:
        if "both" not in said and "dono" not in said or len(options) == 2:
            return list(range(len(options))), quantity
    matches = []
    for index, option in enumerate(options):
        name = words(option["name"])
        core = [w for w in name if w not in SIZES]
        if core and said.issuperset(core):
            sized = len(said & SIZES & set(name))
            matches.append((-len(core), -sized, index))
    # Two dishes in one sentence need a search across a whole menu.
    if not matches or re.search(r"\b(?:and|aur|plus)\b|और|&", rest):
        return None
    return [min(matches)[2]], quantity


def switch_reply(phrase, switch):
    """Read an answer to "switch or keep". Anything vague returns "ask" or None."""
    said = lambda pattern: re.search(pattern, phrase)  # noqa: E731
    negative = said(r"\b(?:no|nope|don'?t|do not|nahi|mat)\b|नहीं")
    new = said(r"\b(?:new|this|latest|naya|other)\b|नया")
    old = said(r"\b(?:earlier|old|previous|first|current|existing|purana|my)\b|पुराना")
    drop = said(r"\b(?:cancel|remove|delete|discard|clear|hatao|hata do)\b|हटा")
    if said(r"\b(?:keep|stay|same restaurant|rakho|rehne do)\b|रखो|रहने दो"):
        return "switch" if new and not old else "keep"
    if drop and new and not old:
        return "keep"
    if negative or phrase == "cancel":
        return "keep"
    if drop and old:
        return "switch"
    if said(
        r"\b(?:switch|change (?:the )?restaurant|start over|replace|badal\w*)\b|बदल"
    ):
        return "switch"
    if switch["to"]["restaurant"].casefold() in phrase:
        return "switch"
    if switch["from"].casefold() in phrase:
        return "keep"
    if phrase in YES or phrase in UNCLEAR or phrase in PLACE:
        return "ask"
    return None


def offer_switch(state, lines, option):
    """One order is one kitchen. Say so, and let the person decide what to give up."""
    current = lines[0]["dish"]["restaurant"]
    state["switch"] = {"from": current, "to": option}
    return (
        f"Your cart is from {current}. {option['name']} is from {option['restaurant']}.\n"
        + SWITCH
    )


SWITCH = "One order can only come from one restaurant. Switch and remove your current items, or keep them?"
HELP = (
    "I can do everything here: find restaurants and dishes, change your cart, place, track or cancel an order, and update your address. I always ask before ordering. "
    "Try “spicy veg under ₹300”, “clear my cart” or “where is my order”. What would you like?"
)
# Questions about the service itself. Without these Genie asks for a dish again.
ANSWERS = (
    (
        r"\b(?:pay|payment|upi|gpay|paytm|cash|cod|credit card|debit card|refund)\b|भुगतान|रिफंड|पेमेंट|यूपीआई|पैसे कैसे|कैश",
        "This is a demo, so no payment is taken and there is nothing to refund.",
    ),
    (
        r"\b(?:human|real person|customer (?:care|support|service)|complain\w*)\b",
        "I can't connect you to a person here. I can cancel an order before cooking starts, or show its status.",
    ),
    (
        r"\b(?:which|what) cit(?:y|ies)\b|\b(?:do|can|will) you deliver\b",
        "We deliver in Bengaluru, Chennai, Delhi, Hyderabad, Mumbai and Pune. Open Profile to change your city.",
    ),
)
QUANTITY = "You can order 1 to 99 of one dish. How many would you like?"
CHEAPEST = re.compile(r"\b(?:cheapest|lowest price|sabse sast[aei])\b|सबसे सस्त")


def service(phrase):
    if intent.foods(phrase):
        return ""
    return next((a for pattern, a in ANSWERS if re.search(pattern, phrase)), "")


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
        if not safety.allergens_known(dish) or blocked - safety.CHECKED:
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


def saved_unlabelled(names):
    return (
        f"Your saved allergies include {', '.join(names)}, which our menus don't label. "
        "I can't check any dish until you change that. Open Profile to edit your allergies."
    )


def acknowledge(state):
    unknown = sorted(set(state.get("exclude", [])) - safety.CHECKED)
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
