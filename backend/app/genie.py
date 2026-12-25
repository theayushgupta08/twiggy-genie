"""Genie controls consent locally and uses the public MCP interface for commerce."""

import asyncio
import json
import os
import re
from contextlib import asynccontextmanager
from datetime import timedelta
from time import monotonic
from uuid import UUID, uuid4

import httpx
import sqlalchemy as sa
from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from . import (
    db,
    dialogue,
    errands,
    heard,
    identity,
    intent,
    language,
    preferences,
    push,
    safety,
    several,
)

router = APIRouter(prefix="/api/chat")
table = db.chats


class Message(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    message: str = Field(min_length=1, max_length=1000)
    conversation_id: UUID | None = None


def safe_failure(name, detail):
    if name in {"preview_order", "approve_order", "place_order"}:
        return "I couldn’t confirm that. Check Orders and review your cart before trying again."
    if name == "cancel_order":
        return "The kitchen has already started, so this order can't be cancelled."
    if "Unknown city" in detail:
        return (
            "We don't deliver to your saved city yet. Choose another city in Profile."
        )
    if "allergen" in detail.lower():
        return "I couldn’t verify the ingredients against your allergies. Let’s try another dish."
    if "diet" in detail.lower():
        return "This dish doesn’t match your diet. Let’s try another dish."
    if "limit" in detail.lower():
        return "That change would exceed your limit. Your cart is unchanged."
    return "I couldn’t complete that step. Please check your cart and try again."


def visible(arguments):
    """Tool inputs for the trace. A confirmation ID is a credential, so hide it."""
    return {
        key: "hidden" if key == "confirmation_id" else value
        for key, value in arguments.items()
        if value not in (None, "", [], 0, False)
    }


class ToolFailure(Exception):
    pass


@asynccontextmanager
async def connect(token):
    url = os.getenv("MCP_URL", "http://127.0.0.1:8000/mcp")
    transport = None
    if os.getenv("TWIGGY_LOCAL_TRANSPORT") == "1":
        from .main import app

        async def embedded(scope, receive, send):
            await app({**scope, "twiggy.embedded": True}, receive, send)

        transport = httpx.ASGITransport(app=embedded)
        url = "http://127.0.0.1:8000/mcp"
    async with httpx.AsyncClient(
        transport=transport,
        headers={"Authorization": "Bearer " + token},
        timeout=30,
        trust_env=not url.startswith("http://127.0.0.1:"),
    ) as http:
        async with streamable_http_client(url, http_client=http) as (read, write, _):
            async with ClientSession(read, write) as client:
                await client.initialize()
                yield client


def claim(uid, cid):
    with db.engine().begin() as conn:
        now, prefs = conn.execute(
            sa.select(
                sa.func.clock_timestamp(), preferences.query(uid).scalar_subquery()
            )
        ).one()
        if cid is not None and cid.version != 4:
            raise HTTPException(404, "Conversation not found")
        until = now + timedelta(seconds=90)
        if cid is None:
            cid = uuid4()
            conn.execute(
                table.insert().values(
                    id=cid,
                    profile_id=uid,
                    updated_at=now,
                    turns=[],
                    state={},
                    busy_until=until,
                )
            )
            return cid, [], {}, until, prefs or {}
        row = conn.execute(
            sa.select(table)
            .where(table.c.id == cid, table.c.profile_id == uid)
            .with_for_update()
        ).one_or_none()
        if not row:
            raise HTTPException(404, "Conversation not found")
        if row.busy_until and row.busy_until > now:
            raise HTTPException(409, "A reply is in progress")
        conn.execute(table.update().where(table.c.id == cid).values(busy_until=until))
        return cid, row.turns, row.state, until, prefs or {}


def save(uid, cid, turns, state, lease):
    with db.engine().begin() as conn:
        conn.execute(
            table.update()
            .where(
                table.c.id == cid,
                table.c.profile_id == uid,
                table.c.busy_until == lease,
            )
            .values(
                turns=turns[-100:],
                state=state,
                updated_at=sa.func.now(),
                busy_until=None,
            )
        )


@router.get("")
def history(user: identity.User, response: Response):
    response.headers["Cache-Control"] = "no-store"
    with db.engine().connect() as conn:
        return [
            {"id": row.id, "title": row.turns[0]["message"][:60]}
            for row in conn.execute(
                sa.select(table.c.id, table.c.turns)
                .where(
                    table.c.profile_id == user.id,
                    sa.func.json_array_length(table.c.turns) > 0,
                )
                .order_by(table.c.updated_at.desc())
                .limit(25)
            )
            if row.turns
        ]


@router.get("/{cid}")
def messages(cid: UUID, user: identity.User, response: Response):
    response.headers["Cache-Control"] = "no-store"
    with db.engine().connect() as conn:
        turns = conn.scalar(
            sa.select(table.c.turns).where(
                table.c.id == cid, table.c.profile_id == user.id
            )
        )
    if turns is None:
        raise HTTPException(404, "Conversation not found")
    return turns


def erase(uid, cid=None):
    """Remove chats from the database for good. Nothing is kept or marked.

    Saved preferences and group orders share this table. Their fixed ids are not
    version 4, so they are never treated as a chat. A reply that is still being
    written cannot bring a chat back, because save() only updates a stored row.
    """
    with db.engine().begin() as conn:
        mine = sa.select(table.c.id).where(table.c.profile_id == uid)
        if cid is not None:
            mine = mine.where(table.c.id == cid)
        chats = [i for i in conn.scalars(mine) if i.version == 4]
        if chats:
            conn.execute(
                table.delete().where(table.c.profile_id == uid, table.c.id.in_(chats))
            )
        return len(chats)


@router.delete("/{cid}", status_code=204, dependencies=identity.browser)
def delete_one(cid: UUID, user: identity.User):
    if not erase(user.id, cid):
        raise HTTPException(404, "Conversation not found")


@router.delete("", status_code=204, dependencies=identity.browser)
def delete_all(user: identity.User):
    erase(user.id)


def summary(cart):
    return (
        ", ".join(
            f"{line['quantity']} × {line['dish']['name']}" for line in cart["items"]
        )
        + f" · ₹{cart['total_inr']} · {cart['eta_minutes']} min"
    )


def shopping(state, cart, ask=None):
    """This prompt never owns a checkout confirmation, even after edits."""
    state.pop("pending", None)
    state["shopping"] = True
    state["venue"] = cart["items"][0]["dish"].get("restaurant_id")
    state["cards"] = [{**i["dish"], "quantity": i["quantity"]} for i in cart["items"]]
    return f"{cart['items'][0]['dish']['restaurant']}\n{summary(cart)}\n{how_many(state, cart, ask)}"


def how_many(state, cart, item_id):
    """The dish is in the cart at once. Its quantity is confirmed right after."""
    line = next(
        (i for i in cart["items"] if item_id and i["dish"]["id"] == item_id), None
    )
    if not line:
        return "Would you like to add anything else?"
    state["counting"] = item_id
    total = " in total" if line["quantity"] > 1 else ""
    return f"How many {line['dish']['name']} would you like{total}?"


def preview(state, data):
    conflict = dialogue.conflict(state, data["cart"]["items"])
    if conflict:
        # A restriction stated after the dish was added must still stop checkout.
        return conflict
    step = data["required_approval"]
    state["pending"] = {"id": data["confirmation_id"], "step": step}
    cart = data["cart"]
    state["cards"] = [{**i["dish"], "quantity": i["quantity"]} for i in cart["items"]]
    question = {
        "above_budget": f"Above your ₹{cart['budget_inr']} budget. Approve an exception?",
        "high_value": "This exceeds ₹2,000. Approve this amount separately?",
        None: "Place this order?",
    }[step]
    return f"{cart['items'][0]['dish']['restaurant']}\n{summary(cart)}\n{question} Reply yes or no."


def option(dish, plan):
    """A shown dish that a later reply can pick by position or by name."""
    return dict(
        item_id=dish["id"],
        quantity=plan.quantity,
        counted=plan.counted,
        max_total_inr=plan.budget,
        name=dish["name"],
        restaurant=dish["restaurant"],
        restaurant_id=dish.get("restaurant_id"),
    )


async def put(state, call, item):
    params = {k: item[k] for k in ("item_id", "quantity", "max_total_inr")}
    state["last_item"] = item["item_id"]
    return await call("add_to_cart", **params)


async def pick(state, call, picked):
    """Add shown dishes, unless the cart already belongs to another restaurant."""
    venues = {p.get("restaurant_id") for p in picked}
    if len(venues) > 1:
        return "Those dishes are from different restaurants, and one order can only come from one. Which one would you like?"
    if venues != {state.get("venue")}:
        lines = (await call("view_cart"))["items"]
        if lines and lines[0]["dish"]["restaurant_id"] not in venues:
            return dialogue.offer_switch(state, lines, picked[0])
    for item in picked:
        cart = await put(state, call, item)
    return shopping(state, cart, unsaid(picked))


def unsaid(picked):
    """The one dish that was added without saying how many."""
    if len(picked) == 1 and not picked[0].get("counted"):
        return picked[0]["item_id"]


# Requests that are never a delivery address.
COMMANDS = {
    "cart",
    "preview",
    "track",
    "usual",
    "remove",
    "clear",
    "cancel",
    "browse",
    "venue",
    "orders",
    "note",
}


async def switch_restaurant(state, call, item):
    """Replace the cart. If the new dish cannot be added, put the old items back."""
    before = (await call("view_cart"))["items"]
    await call("clear_cart")
    try:
        return shopping(state, await put(state, call, item), unsaid([item]))
    except ToolFailure:
        for line in before:
            await call(
                "add_to_cart", item_id=line["dish"]["id"], quantity=line["quantity"]
            )
        raise


async def decide(text, state, call, usage, prefs=None, account=None, rules=False):
    text = heard.cart(text)
    phrase = text.strip().casefold().strip(" .!?।")
    pending = state.pop("pending", None)
    adding = state.pop("shopping", False)
    switch = state.pop("switch", None)
    counting = state.pop("counting", None)
    awaiting = state.pop("awaiting", None)
    if counting and (number := heard.count(text)) is not None:
        if not 1 <= number <= 99:
            state["counting"] = counting
            return dialogue.QUANTITY
        cart = await call("view_cart")
        line = next((i for i in cart["items"] if i["dish"]["id"] == counting), None)
        if line:
            if line["quantity"] != number:
                cart = await call("update_cart", item_id=counting, quantity=number)
            return shopping(state, cart)
    if switch and (number := heard.count(text)) is not None and 1 <= number <= 99:
        # A quantity said early belongs to the dish waiting to be added.
        switch["to"] |= {"quantity": number, "counted": True}
        state["switch"] = switch
        return dialogue.SWITCH
    if awaiting and account and not dialogue.DECLINE.match(phrase):
        # An address can contain any word, so only a clear command overrides it.
        if answer := await errands.details(text, state, call, account):
            return answer
        if (
            intent.parse(text).action not in COMMANDS
            and len(phrase) > 3
            and not errands.NOT_ADDRESS.search(phrase)
        ):
            saved = await errands.deliver_to(text, state, call, account)
            if awaiting == "checkout":
                return saved + "\n" + preview(state, await call("preview_order"))
            return saved + " What would you like?"
    answer = dialogue.switch_reply(phrase, switch) if switch else None
    if answer == "switch":
        return await switch_restaurant(state, call, switch["to"])
    if answer == "ask":
        state["switch"] = switch
        return dialogue.SWITCH
    keeping = answer == "keep"
    if not keeping and dialogue.QUESTION.match(phrase):
        # Answering a question must not throw away the decision it interrupts.
        answer = await dialogue.describe(state, call)
        if answer and pending:
            state["pending"] = pending
            answer += "\nReply yes or no."
        if adding:
            state["shopping"] = True
        if answer:
            return answer
    # Shown dishes stay selectable until a new search, so a second pick works.
    options = state.get("options", [])
    negative = not keeping and phrase in {
        "no",
        "no thanks",
        "nahi",
        "नहीं",
        "nothing else",
    }
    if pending and (negative or dialogue.DECLINE.match(phrase)):
        return "I didn't place an order. Your cart is unchanged."
    if (
        (adding and negative)
        or phrase in dialogue.REVIEW
        or (not pending and phrase in dialogue.PLACE)
    ):
        return preview(state, await call("preview_order"))
    if pending and (
        phrase in dialogue.UNCLEAR or (pending["step"] and phrase in dialogue.PLACE)
    ):
        # Neither word names what is being approved. Ask again and change nothing.
        state["pending"] = pending
        return (
            "Please approve the amount first. Reply yes or no."
            if pending["step"]
            else "Should I place this order? Reply yes or no."
        )
    if phrase in dialogue.YES or (pending and phrase in dialogue.PLACE):
        if adding:
            return "What else would you like to add?"
        if not pending:
            return "There is no active preview. Name a dish, or say “review my order” to check out."
        if pending["step"]:
            return preview(
                state,
                await call(
                    "approve_order",
                    confirmation_id=pending["id"],
                    approve=pending["step"],
                ),
            )
        order = await call("place_order", confirmation_id=pending["id"])
        dialogue.reset(state)
        state["order_id"] = order["order_id"]
        return f"Order placed · ₹{order['cart']['total_inr']}. Follow it in Orders."
    if negative:
        return "I didn't place an order. Your cart is unchanged."
    if dialogue.SMALLTALK.match(phrase):
        return dialogue.HELP
    if account and (answer := await errands.details(text, state, call, account)):
        return answer
    if answer := dialogue.service(phrase):
        return answer
    if intent.impossible_quantity(text):
        return dialogue.QUANTITY
    venues = state.pop("venues", None)
    if venues and (choice := dialogue.chosen(phrase, venues)):
        index = choice[0][0]
        if index < len(venues):
            return await errands.show_menu(
                venues[index]["id"], venues[index]["name"], state, call
            )
    suggested = state.get("suggested")
    if suggested and dialogue.ADD_IT.match(phrase):
        state.pop("suggested")
        return await pick(state, call, [suggested])
    choice = None if keeping else dialogue.chosen(phrase, options)
    if choice:
        indexes, quantity = choice
        if any(index >= len(options) for index in indexes):
            return "Those options have expired. Which dish would you like?"
        state.pop("suggested", None)
        return await pick(
            state,
            call,
            [
                {
                    **options[i],
                    "quantity": quantity or options[i]["quantity"],
                    "counted": bool(quantity) or options[i].get("counted"),
                }
                for i in indexes
            ],
        )
    state.pop("suggested", None)
    cheaper = phrase in {
        "cheaper",
        "something cheaper",
        "anything cheaper",
        "sasta",
        "कुछ सस्ता",
    }
    more = not keeping and dialogue.MORE.search(phrase)
    surprise = phrase in {
        "surprise me",
        "something comforting",
        "quick bite",
        "bring the heat",
    }
    category = None
    unsure = False
    if keeping:
        # Carry on in the same kitchen with other dishes from its menu.
        plan = intent.Intent(action="suggest")
    elif more:
        plan = intent.Intent.model_validate(state.get("search") or {})
        plan.action = "suggest"
    elif surprise:
        plan = intent.Intent(
            action="suggest",
            mild=phrase == "something comforting",
            spice=3 if phrase == "bring the heat" else 0,
            eta=30 if phrase == "quick bite" else None,
        )
    elif cheaper:
        previous = state.get("search")
        if not previous:
            return "Which dish would you like a cheaper option for?"
        plan = intent.Intent.model_validate(previous)
        plan.action = "suggest"
        plan.budget = min(plan.budget or 2147483647, state["price"] * plan.quantity - 1)
    else:
        text = heard.hindi(text)
        meant = heard.dish(text)
        if meant:
            text, said, name = meant
            state["meant"] = [said, name.title()]
        plan, metrics = await intent.interpret(text, rules)
        if not rules:
            usage.update(metrics)
        if plan.action in {"ask", "suggest", "add"}:
            if re.search(r"\bsmoothies?\b|स्मूदी", phrase):
                category = "smoothie"
            elif re.search(
                r"\b(desserts?|mithai|sweets|(?:something|some|kuch) (?:sweet|meetha))\b|मिठाई|मीठा|डेज़र्ट|डेजर्ट",
                phrase,
            ):
                category = "dessert"
            if category:
                plan.action = "suggest"
                plan.query = category
                if plan.cuisine.casefold().rstrip("s") == category:
                    plan.cuisine = ""
            elif re.search(
                r"\b(anything|whatever|kuch bhi|show me something|available on (?:your |the )?menu)\b|कुछ भी|कुछ .*दिखाओ",
                phrase,
            ):
                plan.action = "suggest"
                if not plan.terms and plan.query.casefold() in {
                    "menu",
                    "available",
                    "whatever",
                    "anything",
                    "any",
                    "something",
                }:
                    plan.query = ""
        unsure = plan.action == "add" and heard.unfamiliar(text)
        if unsure:
            # Part of the name is unknown, so offer the nearest and add nothing.
            plan.action = "suggest"
    cheapest = dialogue.CHEAPEST.search(phrase)
    if cheapest and plan.action in {"ask", "add"}:
        plan.action = "suggest"
    dialogue.remember(state, plan)
    if phrase in {"how much", "total", "what's my total", "what is my total"}:
        plan.action = "cart"
    if plan.action == "ask" and dialogue.OPEN_ENDED.search(phrase):
        plan.action = "suggest"
    if plan.action == "ask" and counting:
        state["counting"] = counting
        return dialogue.QUANTITY
    if plan.action == "ask":
        return "Which dish, cuisine or spice level would you like?"
    if plan.action == "note":
        return dialogue.acknowledge(state)
    if plan.action == "browse":
        best = re.search(r"\b(?:best|top|rated|rating)\b|अच्छ|बेस्ट|achh?[aei]", phrase)
        return await errands.browse(plan, state, call, bool(best))
    if plan.action == "venue":
        return await errands.visit(plan.venue, state, call)
    if plan.action == "orders":
        return await errands.past(call)
    if plan.action == "cancel":
        recent = (await call("get_order_history"))["orders"]
        active = [o for o in recent if o["status"] not in {"DELIVERED", "CANCELLED"}]
        if not active:
            return "You have no active order to cancel. To empty your cart, say “clear cart”."
        latest = active[0]
        await call("cancel_order", order_id=latest["order_id"])
        state.pop("order_id", None)
        return f"Order cancelled · ₹{latest['cart']['total_inr']}. Nothing will be delivered."
    if plan.action == "track":
        order_id = state.get("order_id")
        if not order_id:
            recent = (await call("get_order_history"))["orders"]
            if not recent:
                # Before ordering, "how long will it take" is about the cart.
                waiting = await call("view_cart")
                status = r"\b(?:status|track)|स्टेटस|ट्रैक"
                if waiting["items"] and not re.search(status, phrase):
                    return summary(waiting)
                return "No previous orders found."
            order_id = recent[0]["order_id"]
        state["order_id"] = order_id
        order = await call("track_order", order_id=order_id)
        return errands.progress(order)
    if plan.action == "clear":
        await call("clear_cart")
        dialogue.reset(state)
        return "Cart cleared."
    cart = await call("view_cart")
    lines = cart["items"]
    if plan.action in {"cart", "preview"}:
        if not lines:
            return "Your cart is empty. What would you like?"
        if plan.action == "cart":
            return summary(cart) + f"\nYour total is ₹{cart['total_inr']}."
        return preview(state, await call("preview_order"))
    if plan.action in {"quantity", "remove", "swap"}:
        if not lines and suggested and plan.action == "quantity":
            suggested["quantity"] = plan.quantity
            return shopping(state, await put(state, call, suggested))
        selected = [
            line
            for line in lines
            if all(
                word in line["dish"]["name"].casefold()
                for word in plan.terms or [plan.query]
            )
        ]
        if (
            len(selected) != 1
            and not plan.query
            and (plan.delta or plan.action != "remove")
        ):
            # "One more" after an addition means the dish just discussed.
            selected = [r for r in lines if r["dish"]["id"] == state.get("last_item")]
        if phrase == "remove last item" and state.get("last_item"):
            selected = [row for row in lines if row["dish"]["id"] == state["last_item"]]
        if plan.action == "remove" and len(plan.terms) > 1 and not selected:
            # "Remove the dosa and the idli".
            named = [
                line
                for line in lines
                if any(t in line["dish"]["name"].casefold() for t in plan.terms)
            ]
            if named and re.search(r"\b(?:and|aur|plus)\b|और|,", text.casefold()):
                for line in named:
                    await call("remove_from_cart", item_id=line["dish"]["id"])
                return "\n".join(f"Removed {r['dish']['name']}." for r in named)
        if len(selected) != 1:
            if not lines:
                return "Your cart is empty. What would you like?"
            if plan.terms and not selected:
                return f"{' '.join(plan.terms).title()} isn't in your cart.\n{summary(cart)}"
            return "Which cart item should I change?\n" + summary(cart)
        line = selected[0]
        old = line["dish"]
        if plan.action == "remove" and 0 < -plan.delta < line["quantity"]:
            plan.action = "quantity"
        if plan.action == "remove":
            await call("remove_from_cart", item_id=old["id"])
            return "Removed " + old["name"] + "."
        if plan.action == "quantity":
            if plan.delta:
                plan.quantity = line["quantity"] + plan.delta
                if plan.quantity < 1:
                    return f"That would remove {old['name']}. Say “remove {old['name']}” to confirm."
                if plan.quantity > 99:
                    return "You can order up to 99 of one dish."
            return shopping(
                state,
                await call("update_cart", item_id=old["id"], quantity=plan.quantity),
            )
        plan.quantity = line["quantity"]
        plan.query = ""
        plan.terms = []
        prior = state.get("search", {})
        plan.veg |= prior.get("veg", False)
        plan.jain |= prior.get("jain", False)
        if prior.get("eta"):
            plan.eta = min(plan.eta or prior["eta"], prior["eta"])
        if not plan.mild and not plan.spice:
            plan.spice = prior.get("spice", 0)
    if plan.action == "usual":
        recent = [
            o
            for o in (await call("get_order_history"))["orders"]
            if o["status"] != "CANCELLED"
        ]
        if not recent:
            return "No previous order yet. Which dish would you like?"
        saved = recent[0]["cart"]["items"]
        if len(saved) != 1:
            if any(dialogue.rejects(state, i["dish"]) for i in saved):
                return "Which dish from your last order would you like?"
            if (
                lines
                and lines[0]["dish"]["restaurant_id"]
                != saved[0]["dish"]["restaurant_id"]
            ):
                return "Your last order was from another restaurant. Say “clear cart” first, then ask again."
            for item in saved:
                cart = await call(
                    "add_to_cart",
                    item_id=item["dish"]["id"],
                    quantity=item["quantity"],
                )
            return shopping(state, cart)
        plan.quantity = saved[0]["quantity"]
        plan.query = saved[0]["dish"]["name"]
    blocked = set(state.get("exclude", []))
    unknown = sorted(blocked - safety.CHECKED)
    if unknown:
        return dialogue.unverifiable(unknown)
    if plan.budget is not None and plan.budget < 1:
        return "No dish fits that budget."
    args = dict(
        q=plan.query,
        dish_terms=plan.swap_to if plan.action == "swap" else plan.terms,
        cuisine=plan.cuisine,
        veg=plan.veg,
        jain=plan.jain,
        min_spice=plan.spice,
        max_eta=plan.eta,
    )
    # Filter before the search tool trims each restaurant to three dishes.
    if blocked:
        args["exclude_allergens"] = sorted(blocked)
    if plan.mild and plan.action != "swap":
        args["max_spice"] = 2

    unlabelled = []

    async def find_dishes():
        if plan.action == "swap" or lines or plan.action == "usual":
            rid = (
                lines[0]["dish"]["restaurant_id"]
                if lines
                else saved[0]["dish"]["restaurant_id"]
            )
            return (await call("get_menu", restaurant_id=rid, **args))["dishes"]
        else:
            matches = await call(
                "search_restaurants", **args, limit=20, max_price=plan.budget
            )
            unlabelled[:] = matches.get("unlabelled_allergies", [])
            return [d for r in matches["restaurants"] for d in r["dishes"]]

    if category == "dessert" and not plan.cuisine:
        args["q"] = ""
        args["cuisine"] = "Desserts"
    at = state.get("at")
    local = None
    if at and plan.action in {"add", "suggest"} and plan.terms and not plan.venue:
        # The person is looking at this restaurant's menu.
        if not lines or lines[0]["dish"]["restaurant_id"] != at["id"]:
            local = (await call("get_menu", restaurant_id=at["id"], **args))["dishes"]
    dishes = local if local and not lines else await find_dishes()
    if unlabelled:
        return dialogue.saved_unlabelled(unlabelled)
    intro = "I don't know that exact dish. The closest I found: " if unsure else ""
    if category and not dishes:
        # Retry only the missing category. Retain the restaurant, other terms
        # and all dietary, allergy, price, spice and delivery limits.
        args["q"] = plan.query = ""
        args["cuisine"] = plan.cuisine
        dishes = await find_dishes()
        intro = (
            "I couldn't find a smoothie that fits. Here are other options. "
            if category == "smoothie"
            else "I couldn't find a dessert that fits. Here are other options. "
        )
    total = cart["total_inr"] - (line["subtotal_inr"] if plan.action == "swap" else 0)
    cap = plan.budget or cart["max_total_inr"] or cart["budget_inr"]

    def eligible(found, named, total=total):
        """Every hard rule, applied again here whatever the search returned."""
        return [
            d
            for d in found
            if not (plan.action == "swap" and d["id"] == old["id"])
            and not (plan.mild and plan.action == "swap" and d["spice"] >= old["spice"])
            and not (plan.mild and plan.action != "swap" and d["spice"] > 2)
            and not dialogue.rejects(state, d)
            and not any(word in d["name"].casefold() for word in plan.avoid)
            and (
                total + plan.quantity * d["price_inr"] <= cap
                or (
                    # A saved budget is advisory for a dish the person named.
                    not plan.budget and not cart["max_total_inr"] and named
                )
            )
        ]

    named = bool(plan.query or plan.swap_to) and not category
    if local and lines and plan.action == "add":
        there = eligible(local, named, 0)
        if there:
            best = max(there, key=lambda d: d["rating"])
            return dialogue.offer_switch(state, lines, option(best, plan))
    found = dishes
    dishes = eligible(found, named)
    if not dishes and lines and plan.action == "suggest" and not cheaper:
        # A second dish may pass the saved budget. Review still asks for approval.
        dishes = eligible(found, True)
    if more:
        dishes = [d for d in dishes if d["id"] not in state.get("seen", [])]
        if not dishes:
            state.pop("seen", None)
            return "Those are all the dishes that fit. Would you like to change a limit or name a dish?"
    if not dishes and plan.action == "add" and len(plan.terms) > 1:
        several = await dialogue.add_together(
            text, plan, state, cart, args, eligible, call
        )
        if several:
            return several if isinstance(several, str) else shopping(state, several)
    if not dishes and lines and plan.action == "add" and plan.query and not category:
        # This kitchen does not have it. If another one does, let the person choose.
        result = await call(
            "search_restaurants", **args, limit=20, max_price=plan.budget
        )
        elsewhere = eligible(
            [d for r in result["restaurants"] for d in r["dishes"]], named, 0
        )
        if elsewhere:
            best = min(elsewhere, key=lambda d: (d["eta_minutes"], -d["rating"]))
            return dialogue.offer_switch(state, lines, option(best, plan))
    if (
        not dishes
        and (plan.query or plan.cuisine)
        and plan.action != "swap"
        and not category
        and not cheaper
    ):
        venue = plan.query if re.search(r" \d+$", plan.query) else ""
        # Say that the dish is missing, then offer the nearest safe choices.
        # These are suggestions. Nothing enters the cart until one is chosen.
        for words in [*[[t] for t in reversed(plan.terms) if len(plan.terms) > 1], []]:
            args.update(q="", cuisine="", dish_terms=words)
            dishes = eligible(await find_dishes(), True)
            if dishes:
                plan.action, plan.query, plan.terms = "suggest", "", words
                intro = (
                    f"I couldn't find an open {venue.title()} in your city. Another choice: "
                    if venue and not lines
                    else "Your restaurant doesn't have that. The closest there: "
                    if lines
                    else "No matching dish fits your request. The closest I found: "
                )
                break
    if not dishes and plan.swap_to:
        return "This restaurant can't make that swap within your limits. Your cart is unchanged."
    if not dishes and keeping:
        return shopping(state, cart)
    if not dishes:
        if lines and plan.action == "add":
            return "No matching dish here. Would you like to keep shopping here or clear your cart to switch restaurants?"
        if cheaper:
            return "No matching dish costs less within your limits. Would you like a different dish?"
        return (
            "No matching dish fits your constraints. Would you like a different dish?"
        )
    if keeping:
        intro = "Kept your order. Also from this restaurant: "
    elif lines and plan.action == "suggest" and not intro:
        intro = "From the restaurant in your cart: "
    if lines and plan.action == "suggest":
        # Suggest something new when the menu allows it.
        ordered = {line["dish"]["id"] for line in lines}
        dishes = [d for d in dishes if d["id"] not in ordered] or dishes
    wanted = intent.sizes(text) if plan.terms else []
    ranked = sorted(
        dishes,
        key=lambda x: (
            x["price_inr"] * plan.quantity + total > cap,
            sum(size not in x["name"].casefold() for size in wanted),
            x["price_inr"] if cheapest else 0,
            preferences.rank(x, prefs or {}),
            x["eta_minutes"],
            -x["rating"],
            x["price_inr"],
        ),
    )
    if phrase == "surprise me":
        # Rotate amongst close matches only after the usual hard filters.
        count = min(5, len(ranked))
        offset = state.get("rotation", 0) % count
        state["rotation"] = offset + 1
        ranked = ranked[offset:count] + ranked[:offset] + ranked[count:]
    d = ranked[0]
    if plan.action in {"suggest", "add"}:
        state["search"] = plan.model_dump()
        state["price"] = d["price_inr"]
    if plan.action == "suggest":
        choices = ranked[:3]
        seen = state.get("seen", []) if more else []
        state["seen"] = (seen + [x["id"] for x in choices])[-60:]
        state["options"] = [option(x, plan) for x in choices]
        state["suggested"] = state["options"][0]
        state["cards"] = [
            {
                **x,
                "quantity": plan.quantity,
                "option": idx + 1,
                "limit": plan.budget,
                "eta_limit": plan.eta,
                "excluded": sorted(blocked),
            }
            for idx, x in enumerate(choices)
        ]
        return (
            intro
            + f"{d['name']} at {d['restaurant']} · ₹{d['price_inr']} · {d['eta_minutes']} min.{dialogue.caution(plan)} Choose a dish or say “add it” for the first option."
        )
    params = dict(item_id=d["id"], quantity=plan.quantity, max_total_inr=plan.budget)
    state.pop("options", None)
    if plan.action == "swap":
        changed = await call("swap_cart_item", replace_id=old["id"], **params)
    else:
        changed = await call("add_to_cart", **params)
    state["last_item"] = d["id"]
    state.pop("at", None)
    note = dialogue.caution(plan).strip()
    return (note + "\n" if note else "") + shopping(
        state, changed, d["id"] if plan.action == "add" and not plan.counted else None
    )


@router.post("", dependencies=identity.browser)
async def chat(
    body: Message, user: identity.User, request: Request, background: BackgroundTasks
):
    token = request.headers.get("authorization", "").partition(" ")[
        2
    ] or request.cookies.get(identity.COOKIE)
    cid, turns, state, lease, prefs = await run_in_threadpool(
        claim, user.id, body.conversation_id
    )
    queue = asyncio.Queue()
    trace = []
    usage = {"provider": "rules", "tokens": 0}

    async def run():
        needs_address = False
        placed = False
        started = monotonic()
        lang = language.detect(body.message, state.get("language"))
        try:
            async with asyncio.timeout(75), connect(token) as client:

                async def call(name, **kwargs):
                    nonlocal needs_address, placed
                    start = monotonic()
                    result = await client.call_tool(name, kwargs)
                    event = {
                        "name": name,
                        "args": visible(kwargs),
                        "ms": round((monotonic() - start) * 1000),
                        "ok": not result.isError,
                    }
                    trace.append(event)
                    await queue.put({"tool": event})
                    if result.isError:
                        if (
                            name in {"preview_order", "approve_order", "place_order"}
                            and "Delivery address required." in result.content[0].text
                        ):
                            needs_address = True
                            raise ToolFailure("Where should we deliver your order?")
                        if (
                            name == "preview_order"
                            and "Add a dish before previewing."
                            in result.content[0].text
                        ):
                            raise ToolFailure(
                                "Your cart is empty. What would you like?"
                            )
                        raise ToolFailure(safe_failure(name, result.content[0].text))
                    if name == "place_order":
                        placed = True
                    if (
                        name == "cancel_order"
                        and os.getenv("TWIGGY_LOCAL_TRANSPORT") == "1"
                    ):
                        background.add_task(push.follow, user, kwargs["order_id"], True)
                    if (
                        name == "place_order"
                        and os.getenv("TWIGGY_LOCAL_TRANSPORT") == "1"
                    ):
                        background.add_task(
                            push.follow, user, result.structuredContent["order_id"]
                        )
                    return result.structuredContent

                try:
                    account = errands.Account(user)

                    async def one(text, rules):
                        return await decide(
                            text, state, call, usage, prefs, account, rules
                        )

                    answer = await several.answer(body.message, state, one, ToolFailure)
                except ToolFailure as exc:
                    answer = str(exc)
                if needs_address:
                    # The address can be spoken or typed as the next message.
                    state["awaiting"] = "checkout"
                if meant := state.pop("meant", None):
                    answer = (
                        f"I heard “{meant[0]}” and took it as {meant[1]}.\n{answer}"
                    )
        except Exception:
            state.pop("pending", None)
            answer = "I couldn't verify that request. Check your cart and orders before retrying."
            usage["failed"] = True
        state["language"] = lang
        answer = language.localize(answer, lang)
        turn = {
            "needs_address": needs_address,
            "placed": placed,
            "language": lang,
            "cards": state.pop("cards", []),
            "message": body.message,
            "answer": answer,
            "tools": trace,
            "usage": usage,
            "ms": round((monotonic() - started) * 1000),
            "order_id": state.get("order_id"),
            "pending": "pending" in state,
            "shopping": bool(state.get("shopping")),
            "counting": bool(state.get("counting")),
            "choosing": bool(state.get("options")),
            "switch": {
                "from": state["switch"]["from"],
                "to": state["switch"]["to"]["restaurant"],
            }
            if "switch" in state
            else None,
            "approval": (state.get("pending") or {}).get("step"),
        }
        try:
            await run_in_threadpool(save, user.id, cid, turns + [turn], state, lease)
            for line in answer.splitlines(keepends=True):
                await queue.put({"delta": line})
            await queue.put({"turn": turn})
        finally:
            await queue.put(None)

    async def stream():
        task = asyncio.create_task(run())
        yield "data: " + json.dumps({"id": str(cid)}) + "\n\n"
        while (event := await queue.get()) is not None:
            yield "data: " + json.dumps(event) + "\n\n"
        await task

    return StreamingResponse(
        stream(),
        background=background,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
