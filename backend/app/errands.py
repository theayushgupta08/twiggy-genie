"""Everything Genie does besides choosing a dish: restaurants, past orders and
delivery details."""

import re

from starlette.concurrency import run_in_threadpool

from . import dialogue, identity, safety

STATUS = {
    "PLACED": "placed. Waiting for the restaurant to accept it.",
    "ACCEPTED": "accepted. The restaurant will start cooking soon.",
    "PREPARING": "preparing. Your food is being cooked.",
    "OUT_FOR_DELIVERY": "out for delivery. Your food is on the way.",
    "DELIVERED": "delivered. Enjoy your meal!",
    "CANCELLED": "cancelled. Nothing will be delivered.",
}


def contents(cart):
    items = ", ".join(f"{i['quantity']} × {i['dish']['name']}" for i in cart["items"])
    venue = cart["items"][0]["dish"]["restaurant"] if cart["items"] else ""
    return f"{venue} · {items} · ₹{cart['total_inr']}"


def progress(order):
    return f"Order status · {STATUS[order['status']]}\n{contents(order['cart'])}"


async def past(call):
    recent = (await call("get_order_history"))["orders"]
    if not recent:
        return "No previous orders found."
    lines = [
        f"{n}. {contents(o['cart'])} · {o['status'].replace('_', ' ').lower()}"
        for n, o in enumerate(recent, 1)
    ]
    return "Your recent orders:\n" + "\n".join(lines)


async def browse(plan, state, call, best=False):
    """Open restaurants, optionally by cuisine or by a dish they serve."""
    wanted = {"cuisine": plan.cuisine, "dish_terms": plan.terms, "veg": plan.veg}
    found = await call(
        "search_restaurants",
        **{k: v for k, v in wanted.items() if v},
        limit=20 if best else 5,
    )
    if found.get("unlabelled_allergies"):
        return dialogue.saved_unlabelled(found["unlabelled_allergies"])
    rows = found["restaurants"]
    if not rows:
        if any(wanted.values()):
            return "No open restaurant matches that. Say “show restaurants” to see the others."
        return "No open restaurant fits your profile right now. Try another city?"
    if best:
        rows = sorted(rows, key=lambda r: -r["rating"])[:5]
    return listed(
        state,
        rows,
        f"{found['total']} restaurants are open for your profile. Top picks:",
    )


def listed(state, rows, title):
    # "The second one" now means a restaurant.
    state.pop("options", None)
    state.pop("suggested", None)
    state["venues"] = [{"id": r["id"], "name": r["name"]} for r in rows]
    return (
        title
        + "\n"
        + "\n".join(f"{r['name']} · {r['cuisine']} · ★ {r['rating']}" for r in rows)
        + "\nWhich one would you like to order from?"
    )


async def visit(name, state, call):
    """Open a restaurant by name. Several branches share one name."""
    found = (await call("search_restaurants", q=name, limit=20))["restaurants"]
    rows = [
        r for r in found if re.search(rf"\b{re.escape(name)}\b", r["name"].casefold())
    ]
    if not rows:
        return (
            f"I couldn't find an open {name.title()} for you in your city. "
            "Say “show restaurants” to see what is open."
        )
    if len(rows) > 1:
        return listed(state, rows, f"There is more than one {name.title()}:")
    return await show_menu(rows[0]["id"], rows[0]["name"], state, call)


async def show_menu(rid, name, state, call):
    args = {}
    if state.get("exclude"):
        args["exclude_allergens"] = state["exclude"]
    dishes = (await call("get_menu", restaurant_id=rid, **args))["dishes"]
    dishes = [d for d in dishes if not dialogue.rejects(state, d)]
    unknown = sorted(set(state.get("exclude", [])) - safety.CHECKED)
    if unknown:
        return dialogue.unverifiable(unknown)
    if not dishes:
        return f"{name} has nothing that fits your profile. Try another restaurant?"
    dishes.sort(key=lambda d: (-d["rating"], d["price_inr"]))
    # "Add pani puri" next means this restaurant.
    state["at"] = {"id": rid, "name": name}
    top, cores = [], set()
    for d in dishes:
        core = re.sub(r" \(.*", "", d["name"])
        if core not in cores and len(top) < 3:
            cores.add(core)
            top.append(d)
    state["options"] = [
        dict(
            item_id=d["id"],
            quantity=1,
            max_total_inr=None,
            name=d["name"],
            restaurant=name,
            restaurant_id=rid,
        )
        for d in top
    ]
    state["cards"] = [
        {**d, "quantity": 1, "option": n, "excluded": state.get("exclude", [])}
        for n, d in enumerate(top, 1)
    ]
    # One entry for each dish, whatever sizes it comes in.
    lowest = {}
    for d in dishes:
        core = re.sub(r" \(.*", "", d["name"])
        lowest[core] = min(d["price_inr"], lowest.get(core, d["price_inr"]))
    listing = ", ".join(f"{core} ₹{price}" for core, price in list(lowest.items())[:8])
    more = f" and {len(lowest) - 8} more" if len(lowest) > 8 else ""
    return f"{name} is open. On the menu: {listing}{more}.\nWhich dish should I add?"


CITIES = {
    "Bengaluru": "bengaluru|bangalore|bengalooru|बेंगलुरु|बंगलौर|बैंगलोर|बेंगलूरु",
    "Chennai": "chennai|madras|चेन्नई",
    "Delhi": "new delhi|delhi|dilli|दिल्ली",
    "Hyderabad": "hyderabad|हैदराबाद",
    "Mumbai": "mumbai|bombay|मुंबई|मुम्बई",
    "Pune": "pune|poona|पुणे|पूना|पुने",
}
ASKS = r"(?:what(?:'s| is)|show|tell me|check|batao|which|क्या|बताओ|दिखाओ)"
ADDRESS = r"(?:address|एड्रेस|अड्रेस|पता|location|लोकेशन)"
CHANGES = r"(?:change|set|update|edit|make|switch|new|badal\w*|बदल\S*|सेट|चेंज|अपडेट|नया)"
NOT_ADDRESS = re.compile(
    r"^(?:please )?(?:add|order|show|find|what|where|how|which|why|remove|suggest|i want|hi|hello|help|yes|ok|okay|haan|हां|हाँ)\b"
    r"|(?:दिखाओ|बताओ|चाहिए|जोड़ो|जोड़ दो|(?:ऐड|एड) (?:करो|कर दो)|हटाओ)$"
)
GO_AHEAD = "What is the full delivery address?"


def city_in(text):
    return next((c for c, p in CITIES.items() if re.search(rf"\b(?:{p})", text)), None)


async def details(text, state, call, account):
    """Read or change the city, address and budget. None if this is about food."""
    said = text.casefold().strip(" .!?।")
    whose = r"\b(?:my|delivery|mera|meri)\b|मेरा|मेरी|डिलीवरी|अपना"
    if re.search(r"\b(?:my )?profile\b|प्रोफाइल", said):
        me = account.read()
        return (
            f"Deliver to: {me['address'] or 'no address yet'}, {me['city']}\n"
            f"Budget: ₹{me['budget']} · Diet: {me['diet']} · "
            f"Allergies: {', '.join(me['allergens']) or 'none'}"
        )
    # Before any address rule: "change my address to 5 Delhi Road" is an address.
    if re.search(ADDRESS, said) and (
        re.search(CHANGES, said) or re.search(whose, said) or re.match(ASKS, said)
    ):
        given = re.search(
            rf"{ADDRESS}(?:\s+(?:to|is|as|hai|है|को|badal(?:kar| kar| ke)?|बदलकर|बदल कर))+\s+(.{{4,}})",
            text.strip(),
            re.I,
        )
        value = given and re.sub(
            r"\s+(?:kar do|kar dijiye|कर दो|कर दीजिए|है)$", "", given[1]
        )
        if value and not re.fullmatch(r"(?:kya|क्या|बदल\S*).*", value):
            return await deliver_to(value, state, call, account)
        if re.search(CHANGES, said):
            state["awaiting"] = "address"
            return GO_AHEAD
        now = account.read()
        if now["address"]:
            return f"Your delivery address is {now['address']}, {now['city']}."
        state["awaiting"] = "address"
        return "You have no saved address. " + GO_AHEAD
    town = city_in(said)
    if re.search(r"\b(?:city|शहर)\b|शहर|सिटी", said) or (
        town
        and re.search(
            r"\b(?:i am|i'm|deliver|move|moved|switch|change)\b.*\b(?:in|to)\b|में हूं|में हूँ",
            said,
        )
    ):
        if not town:
            if re.search(CHANGES, said):
                return "Which city? We deliver in Bengaluru, Chennai, Delhi, Hyderabad, Mumbai and Pune."
            if re.search(whose, said):
                return f"Your delivery city is {account.read()['city']}."
            return None
        if town == account.read()["city"]:
            return f"Your delivery city is {town}."
        if (await call("view_cart"))["items"]:
            return f"Your cart is from a restaurant in {account.read()['city']}. Say “clear cart” first, then I can switch to {town}."
        await account.save(city=town, address="")
        for key in ("at", "venues", "options", "suggested"):
            state.pop(key, None)
        state["awaiting"] = "address"
        return f"Delivery city changed to {town}. {GO_AHEAD}"
    if re.search(r"budget|बजट", said) and re.search(whose, said):
        amount = re.search(r"(?:₹|rs\.?\s*)?(\d[\d,]*)", said)
        if amount and re.search(CHANGES + "|कर|kar", said):
            value = int(amount[1].replace(",", ""))
            if not 0 < value <= 100000:
                return "Please choose a budget from ₹1 to ₹1,00,000."
            await account.save(budget=value)
            return f"Your budget is now ₹{value} an order."
        if not amount and re.search(CHANGES, said):
            return "What should your budget be? Say “set my budget to 500”."
        if not amount:
            return f"Your budget is ₹{account.read()['budget']} an order."
    if re.search(CHANGES, said) and re.search(
        r"\bmy (?:diet|allerg\w+)\b|मेरी (?:डाइट|एलर्जी)", said
    ):
        # A misheard word here could make an unsafe dish look safe.
        return "Please change your saved diet or allergies in Profile. A misheard word there could be unsafe."
    return None


async def deliver_to(value, state, call, account):
    value = value.strip(" .।")[:500]
    await account.save(address=value)
    return f"Delivery address saved: {value}, {account.read()['city']}."


class Account:
    """The signed-in person's saved details, for the length of one reply."""

    def __init__(self, user):
        self.user = user

    def read(self):
        return self.user.model_dump()

    async def save(self, **changes):
        body = identity.Profile(
            **{
                **self.user.model_dump(include=set(identity.Profile.model_fields)),
                **changes,
            }
        )
        await run_in_threadpool(identity.update_profile, self.user, body)
        self.user = self.user.model_copy(update=changes)
