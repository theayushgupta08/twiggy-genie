"""Cart commands use a profile row lock, including on the first add."""

import hashlib
import json
from typing import Annotated
from uuid import NAMESPACE_URL, uuid5

import sqlalchemy as sa
from fastapi import APIRouter, Header, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.dialects.postgresql import insert

from . import db
from .catalogue import Filters, MenuItem, menu_rows
from .identity import User, browser
from .safety import problems

router = APIRouter(prefix="/api/cart")


class Quantity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_total_inr: int | None = Field(default=None, strict=True, ge=1, le=2147483647)
    quantity: int = Field(strict=True, ge=1, le=99)


class Add(Quantity):
    idempotency_key: str | None = Field(None, min_length=1, max_length=128)
    item_id: str = Field(min_length=1, max_length=64)
    quantity: int = Field(default=1, strict=True, ge=1, le=99)


class Line(BaseModel):
    dish: MenuItem
    quantity: int
    subtotal_inr: int


class Cart(BaseModel):
    revision: int
    max_total_inr: int | None
    items: list[Line]
    total_inr: int
    budget_inr: int
    over_budget: bool
    eta_minutes: int | None
    issues: list[str]


def cart_state(
    user,
    action="view",
    item_id=None,
    quantity=None,
    limit=None,
    replace_id=None,
    request_key=None,
) -> Cart:
    with db.engine().begin() as conn:
        if request_key:
            # Serialize before checking the bounded, user-specific replay ledger.
            p = db.profiles
            conn.execute(sa.select(p.c.id).where(p.c.id == user.id).with_for_update())
            docs = db.chats
            key = uuid5(NAMESPACE_URL, f"twiggy:cart-requests:{user.id}")
            fingerprint = hashlib.sha256(
                json.dumps([action, item_id, quantity, limit, replace_id]).encode()
            ).hexdigest()
            tag = hashlib.sha256(request_key.encode()).hexdigest()
            records = (
                conn.scalar(
                    sa.select(docs.c.state).where(
                        docs.c.id == key, docs.c.profile_id == user.id
                    )
                )
                or {}
            )
            if tag in records:
                if records[tag] != fingerprint:
                    raise HTTPException(
                        409, "Request key reused with different cart details."
                    )
                return locked_cart(conn, user.id, "view")
            records = dict(list(records.items())[-63:])
            records[tag] = fingerprint
            stmt = insert(docs).values(
                id=key,
                profile_id=user.id,
                state=records,
                turns=[],
                updated_at=sa.func.now(),
            )
            conn.execute(
                stmt.on_conflict_do_update(
                    index_elements=[docs.c.id],
                    set_={"state": records, "updated_at": sa.func.now()},
                    where=docs.c.profile_id == user.id,
                )
            )
        return locked_cart(conn, user.id, action, item_id, quantity, limit, replace_id)


def locked_cart(
    conn, uid, action="review", item_id=None, quantity=None, limit=None, replace_id=None
) -> Cart:
    p, c, lines = db.profiles, db.carts, db.cart_items
    profile = conn.execute(
        sa.select(p).where(p.c.id == uid).with_for_update(read=action == "view")
    ).one()
    revision, cap = conn.execute(
        sa.select(c.c.revision, c.c.max_total_inr).where(c.c.profile_id == uid)
    ).one_or_none() or (0, None)
    if limit is not None:
        cap = min(limit, cap) if cap is not None else limit
    owned = lines.c.profile_id == uid
    amounts = dict(
        conn.execute(sa.select(lines.c.item_id, lines.c.quantity).where(owned)).all()
    )
    if replace_id:
        if replace_id not in amounts or replace_id == item_id:
            raise HTTPException(409, "The item to replace has changed.")
        amounts.pop(replace_id)
    if action == "clear":
        amounts.clear()
    elif action == "add":
        amounts[item_id] = amounts.get(item_id, 0) + quantity
        if amounts[item_id] > 99:
            raise HTTPException(422, "Limit of 99 per dish.")
    elif action in ("set", "remove"):
        if item_id not in amounts:
            raise HTTPException(404, "Item not in cart.")
        if action == "remove":
            del amounts[item_id]
        else:
            amounts[item_id] = quantity
    if action in ("add", "set", "review"):
        # Hold shared locks on availability and prices through the write. Lock
        # restaurants first, as the catalogue importer does, to avoid a deadlock.
        venues = sa.select(db.items.c.restaurant_id).where(db.items.c.id.in_(amounts))
        for query in (
            sa.select(db.restaurants.c.id)
            .where(db.restaurants.c.id.in_(venues))
            .order_by(db.restaurants.c.id),
            sa.select(db.items.c.id)
            .where(db.items.c.id.in_(amounts))
            .order_by(db.items.c.id),
        ):
            conn.execute(query.with_for_update(read=True)).all()
    dishes = menu_rows(conn, Filters(), item_ids=list(amounts)) if amounts else []
    if len(dishes) != len(amounts):
        raise HTTPException(404, "Unknown menu item.")
    issues = problems(dishes, profile)
    if not amounts:
        cap = None
    if cap and sum(d.price_inr * amounts[d.id] for d in dishes) > cap:
        issues.append(f"Cart exceeds the explicit ₹{cap} limit.")
    if action in ("add", "set", "review") and issues:
        raise HTTPException(409, issues[0])
    # Reviews, approvals and placement all pass through this profile lock.
    # Evaluation tokens intentionally have no delivery address in their contract.
    if (
        action == "review"
        and amounts
        and profile.kind != "eval"
        and not profile.address.strip()
    ):
        raise HTTPException(409, "Delivery address required.")
    if action not in ("view", "review"):
        conn.execute(db.previews.delete().where(db.previews.c.profile_id == uid))
        stmt = insert(c).values(profile_id=uid, revision=1, max_total_inr=cap)
        revision = conn.scalar(
            stmt.on_conflict_do_update(
                index_elements=["profile_id"],
                set_={"revision": c.c.revision + 1, "max_total_inr": cap},
            ).returning(c.c.revision)
        )
        if replace_id:
            conn.execute(lines.delete().where(owned, lines.c.item_id == replace_id))
        if action == "clear":
            conn.execute(db.invites.delete().where(db.invites.c.profile_id == uid))
            conn.execute(lines.delete().where(owned))
        elif action == "remove":
            conn.execute(lines.delete().where(owned, lines.c.item_id == item_id))
        else:
            stmt = insert(lines).values(
                profile_id=uid, item_id=item_id, quantity=amounts[item_id]
            )
            conn.execute(
                stmt.on_conflict_do_update(
                    index_elements=["profile_id", "item_id"],
                    set_={"quantity": amounts[item_id]},
                )
            )
    items = [
        Line(dish=d, quantity=amounts[d.id], subtotal_inr=d.price_inr * amounts[d.id])
        for d in dishes
    ]
    total = sum(item.subtotal_inr for item in items)
    return Cart(
        revision=revision,
        max_total_inr=cap,
        items=items,
        total_inr=total,
        budget_inr=profile.budget,
        over_budget=total > profile.budget,
        eta_minutes=None
        if issues
        else max((d.eta_minutes for d in dishes), default=None),
        issues=issues,
    )


@router.get("")
def view(user: User, response: Response) -> Cart:
    response.headers["Cache-Control"] = "no-store"
    return cart_state(user)


RequestKey = Annotated[
    str | None, Header(alias="Idempotency-Key", min_length=1, max_length=128)
]


@router.post("/items", dependencies=browser)
def add(user: User, body: Add, request_key: RequestKey = None) -> Cart:
    return cart_state(
        user,
        "add",
        body.item_id,
        body.quantity,
        body.max_total_inr,
        request_key=request_key or body.idempotency_key,
    )


@router.patch("/items/{item_id}", dependencies=browser)
def update(
    user: User, item_id: str, body: Quantity, request_key: RequestKey = None
) -> Cart:
    return cart_state(
        user, "set", item_id, body.quantity, body.max_total_inr, request_key=request_key
    )


@router.delete("/items/{item_id}", dependencies=browser)
def remove(user: User, item_id: str, request_key: RequestKey = None) -> Cart:
    return cart_state(user, "remove", item_id, request_key=request_key)


@router.delete("", dependencies=browser)
def clear(user: User, request_key: RequestKey = None) -> Cart:
    return cart_state(user, "clear", request_key=request_key)
