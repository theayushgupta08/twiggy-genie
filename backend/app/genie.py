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
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import db, identity, intent, language, preferences, push, safety

router = APIRouter(prefix="/api/chat")
table = db.chats


class Message(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    conversation_id: UUID | None = None


def safe_failure(name, detail):
    if name in {"preview_order", "approve_order", "place_order"}:
        return "I couldn’t confirm that. Check Orders and review your cart before trying again."
    if "allergen" in detail.lower():
        return "I couldn’t verify the ingredients against your allergies. Let’s try another dish."
    if "diet" in detail.lower():
        return "This dish doesn’t match your diet. Let’s try another dish."
    if "limit" in detail.lower():
        return "That change would exceed your limit. Your cart is unchanged."
    return "I couldn’t complete that step. Please check your cart and try again."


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


def summary(cart):
    return (
        ", ".join(
            f"{line['quantity']} × {line['dish']['name']}" for line in cart["items"]
        )
        + f" · ₹{cart['total_inr']} · {cart['eta_minutes']} min"
    )


def shopping(state, cart):
    """This prompt never owns a checkout confirmation, even after edits."""
    state.pop("pending", None)
    state["shopping"] = True
    state["cards"] = [{**i["dish"], "quantity": i["quantity"]} for i in cart["items"]]
    return f"{cart['items'][0]['dish']['restaurant']}\n{summary(cart)}\nWould you like to add anything else?"


def preview(state, data):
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


async def decide(text, state, call, usage, prefs=None):
    phrase = text.strip().casefold().strip(" .!?।")
    options = state.pop("options", [])
    pending = state.pop("pending", None)
    adding = state.pop("shopping", False)
    negative = phrase in {"no", "no thanks", "nahi", "नहीं", "nothing else"}
    if (adding and negative) or phrase in {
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
    }:
        return preview(state, await call("preview_order"))
    if phrase in {"yes", "yes please", "confirm", "haan", "han", "हाँ", "हां", "जी हाँ"}:
        if adding:
            return "What else would you like to add?"
        if not pending:
            return "There is no active preview. What would you like to order?"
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
        state.clear()
        state["order_id"] = order["order_id"]
        return f"Order placed · ₹{order['cart']['total_inr']}. Follow it in Orders."
    if negative:
        return "I didn't place an order. Your cart is unchanged."
    choice = re.fullmatch(r"add option ([123])", phrase)
    if choice:
        state.pop("suggested", None)
        index = int(choice[1]) - 1
        if index >= len(options):
            return "Those options have expired. Which dish would you like?"
        state["last_item"] = options[index]["item_id"]
        return shopping(state, await call("add_to_cart", **options[index]))
    suggested = state.pop("suggested", None)
    if suggested and phrase in {"add it", "order it", "add karo", "जोड़ो"}:
        state["last_item"] = suggested["item_id"]
        return shopping(state, await call("add_to_cart", **suggested))
    cheaper = phrase in {
        "cheaper",
        "something cheaper",
        "anything cheaper",
        "sasta",
        "कुछ सस्ता",
    }
    surprise = phrase in {
        "surprise me",
        "something comforting",
        "quick bite",
        "bring the heat",
    }
    category = None
    if surprise:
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
        plan, metrics = await intent.interpret(text)
        usage.update(metrics)
        if plan.action in {"ask", "suggest", "add"}:
            if re.search(r"\bsmoothies?\b|स्मूदी", phrase):
                category = "smoothie"
            elif re.search(r"\b(desserts?|mithai)\b|मिठाई|डेज़र्ट|डेजर्ट", phrase):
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
    if phrase in {"how much", "total", "what's my total", "what is my total"}:
        plan.action = "cart"
    if (
        plan.action == "ask"
        and prefs
        and phrase in {"suggest something", "recommend something", "what should i eat"}
    ):
        plan.action = "suggest"
    if plan.action == "ask":
        return "Which dish, cuisine or spice level would you like?"
    if plan.action == "track":
        order_id = state.get("order_id")
        if not order_id:
            recent = (await call("get_order_history"))["orders"]
            if not recent:
                return "No previous orders found."
            order_id = recent[0]["order_id"]
        state["order_id"] = order_id
        order = await call("track_order", order_id=order_id)
        return "Order status · " + order["status"].replace("_", " ").lower()
    if plan.action == "clear":
        await call("clear_cart")
        state.clear()
        return "Cart cleared."
    cart = await call("view_cart")
    lines = cart["items"]
    if plan.action in {"cart", "preview"}:
        if not lines:
            return "Your cart is empty. What would you like?"
        if plan.action == "cart":
            return summary(cart)
        return preview(state, await call("preview_order"))
    if plan.action in {"quantity", "remove", "swap"}:
        if not lines and suggested and plan.action == "quantity":
            suggested["quantity"] = plan.quantity
            return shopping(state, await call("add_to_cart", **suggested))
        selected = [
            line
            for line in lines
            if not plan.query or plan.query in line["dish"]["name"].casefold()
        ]
        if phrase == "remove last item" and state.get("last_item"):
            selected = [row for row in lines if row["dish"]["id"] == state["last_item"]]
        if len(selected) != 1:
            return "Which cart item should I change?"
        line = selected[0]
        old = line["dish"]
        if plan.action == "remove":
            await call("remove_from_cart", item_id=old["id"])
            return "Removed " + old["name"] + "."
        if plan.action == "quantity":
            return shopping(
                state,
                await call("update_cart", item_id=old["id"], quantity=plan.quantity),
            )
        plan.quantity = line["quantity"]
        plan.query = ""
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
            return "Which dish from your last order would you like?"
        plan.quantity = saved[0]["quantity"]
        plan.query = saved[0]["dish"]["name"]
    blocked = safety.expand(plan.exclude) | set(state.get("exclude", []))
    state["exclude"] = sorted(blocked)
    if plan.budget is not None and plan.budget < 1:
        return "No dish fits that budget."
    args = dict(
        q=plan.query,
        dish_terms=[] if plan.action == "swap" else plan.terms,
        cuisine=plan.cuisine,
        veg=plan.veg,
        jain=plan.jain,
        min_spice=plan.spice,
        max_eta=plan.eta,
    )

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
            return [d for r in matches["restaurants"] for d in r["dishes"]]

    if category == "dessert" and not plan.cuisine:
        args["q"] = ""
        args["cuisine"] = "Desserts"
    dishes = await find_dishes()
    intro = ""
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
    if plan.action == "swap":
        dishes = [
            d
            for d in dishes
            if d["id"] != old["id"] and (not plan.mild or d["spice"] < old["spice"])
        ]
    elif plan.mild:
        dishes = [d for d in dishes if d["spice"] <= 2]
    if blocked:
        dishes = [
            d
            for d in dishes
            if safety.allergens_known(d)
            and not blocked.intersection(safety.expand(d["allergens"]))
            and not blocked - safety.ALIASES.keys()
        ]
    total = cart["total_inr"] - (line["subtotal_inr"] if plan.action == "swap" else 0)
    cap = plan.budget or cart["max_total_inr"] or cart["budget_inr"]
    dishes = [
        d
        for d in dishes
        if total + plan.quantity * d["price_inr"] <= cap
        or (
            not plan.budget
            and not cart["max_total_inr"]
            and plan.query
            and not category
        )
    ]
    if not dishes:
        if lines and plan.action == "add":
            return "No matching dish here. Would you like to keep shopping here or clear your cart to switch restaurants?"
        return (
            "No matching dish fits your constraints. Would you like a different dish?"
        )
    ranked = sorted(
        dishes,
        key=lambda x: (
            x["price_inr"] * plan.quantity + total > cap,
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
        state["options"] = [
            dict(item_id=x["id"], quantity=plan.quantity, max_total_inr=plan.budget)
            for x in choices
        ]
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
            + f"{d['name']} at {d['restaurant']} · ₹{d['price_inr']} · {d['eta_minutes']} min. Choose a dish or say “add it” for the first option."
        )
    params = dict(item_id=d["id"], quantity=plan.quantity, max_total_inr=plan.budget)
    if plan.action == "swap":
        changed = await call("swap_cart_item", replace_id=old["id"], **params)
    else:
        changed = await call("add_to_cart", **params)
    state["last_item"] = d["id"]
    return shopping(state, changed)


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
                        name == "place_order"
                        and os.getenv("TWIGGY_LOCAL_TRANSPORT") == "1"
                    ):
                        background.add_task(
                            push.follow, user, result.structuredContent["order_id"]
                        )
                    return result.structuredContent

                try:
                    answer = await decide(body.message, state, call, usage, prefs)
                except ToolFailure as exc:
                    answer = str(exc)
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
