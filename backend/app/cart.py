"""Cart commands use a profile row lock, including on the first add."""

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.dialects.postgresql import insert

from . import db
from .catalogue import Filters, MenuItem, menu_rows
from .identity import User, browser

router = APIRouter(prefix="/api/cart")


class Quantity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    quantity: int = Field(strict=True, ge=1, le=99)


class Add(Quantity):
    item_id: str = Field(min_length=1, max_length=64)
    quantity: int = Field(default=1, strict=True, ge=1, le=99)


class Line(BaseModel):
    dish: MenuItem
    quantity: int
    subtotal_inr: int


class Cart(BaseModel):
    revision: int
    items: list[Line]
    total_inr: int
    budget_inr: int
    over_budget: bool
    eta_minutes: int | None
    issues: list[str]


def problems(dishes, profile):
    errors = set()
    if len({d.restaurant_id for d in dishes}) > 1:
        errors.add("Clear your cart before switching restaurants.")
    for d in dishes:
        if not d.is_open:
            errors.add("This restaurant is closed.")
        if d.city != profile.city:
            errors.add(
                "Choose a restaurant in your delivery city or update your profile."
            )
        allowed = {
            "veg": d.diet == "Veg",
            "jain": d.jain and d.diet == "Veg",
            "eggetarian": d.diet != "Non-veg",
            "nonveg": True,
        }
        if not allowed[profile.diet]:
            errors.add(f"{d.name} conflicts with your diet.")
        listed = {a.casefold() for a in d.allergens}
        if "milk" in listed:
            listed.add("dairy")
        if "wheat" in listed:
            listed.add("gluten")
        if "cashew" in listed:
            listed.update(["nuts", "tree nuts"])
        if "peanut" in listed:
            listed.add("nuts")
        if listed.intersection(profile.allergens):
            errors.add(f"{d.name} contains a saved allergen.")
    return sorted(errors)


def cart_state(user, action="view", item_id=None, quantity=None) -> Cart:
    p, c, lines = db.profiles, db.carts, db.cart_items
    uid = user.id
    with db.engine().begin() as conn:
        profile = conn.execute(
            sa.select(p).where(p.c.id == uid).with_for_update(read=action == "view")
        ).one()
        revision = (
            conn.scalar(sa.select(c.c.revision).where(c.c.profile_id == uid)) or 0
        )
        owned = lines.c.profile_id == uid
        amounts = dict(
            conn.execute(
                sa.select(lines.c.item_id, lines.c.quantity).where(owned)
            ).all()
        )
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

        if action in ("add", "set"):
            # Hold shared locks on availability and prices through the write.
            conn.execute(
                sa.select(db.items.c.id)
                .join(db.restaurants)
                .where(db.items.c.id.in_(amounts))
                .with_for_update(read=True)
            ).all()
        dishes = menu_rows(conn, Filters(), item_ids=list(amounts)) if amounts else []
        if len(dishes) != len(amounts):
            raise HTTPException(404, "Unknown menu item.")
        issues = problems(dishes, profile)
        if action in ("add", "set") and issues:
            raise HTTPException(409, issues[0])

        if action != "view":
            stmt = insert(c).values(profile_id=uid, revision=1)
            revision = conn.scalar(
                stmt.on_conflict_do_update(
                    index_elements=["profile_id"], set_={"revision": c.c.revision + 1}
                ).returning(c.c.revision)
            )
            if action == "clear":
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
            Line(
                dish=d, quantity=amounts[d.id], subtotal_inr=d.price_inr * amounts[d.id]
            )
            for d in dishes
        ]
        total = sum(item.subtotal_inr for item in items)
        return Cart(
            revision=revision,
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


@router.post("/items", dependencies=browser)
def add(user: User, body: Add) -> Cart:
    return cart_state(user, "add", body.item_id, body.quantity)


@router.patch("/items/{item_id}", dependencies=browser)
def update(user: User, item_id: str, body: Quantity) -> Cart:
    return cart_state(user, "set", item_id, body.quantity)


@router.delete("/items/{item_id}", dependencies=browser)
def remove(user: User, item_id: str) -> Cart:
    return cart_state(user, "remove", item_id)


@router.delete("", dependencies=browser)
def clear(user: User) -> Cart:
    return cart_state(user, "clear")
