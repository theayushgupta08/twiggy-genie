"""An invite grants one capability: contribute a dish to the host cart."""

import secrets
from datetime import timedelta
from hashlib import sha256
from uuid import NAMESPACE_URL, uuid5

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.dialects.postgresql import insert

from . import db, safety
from .cart import locked_cart
from .identity import User, browser

router = APIRouter(prefix="/api/groups", dependencies=browser)
links = db.invites


def digest(key):
    return sha256(key.encode()).hexdigest()


def room_id(owner):
    return uuid5(NAMESPACE_URL, f"twiggy:group:{owner}")


def members(conn, owner):
    table = db.chats
    return (
        conn.scalar(
            sa.select(table.c.state).where(
                table.c.profile_id == owner, table.c.id == room_id(owner)
            )
        )
        or {}
    )


def save(conn, owner, people):
    table = db.chats
    stmt = insert(table).values(
        id=room_id(owner),
        profile_id=owner,
        turns=[],
        state=people,
        updated_at=sa.func.now(),
    )
    conn.execute(
        stmt.on_conflict_do_update(
            index_elements=[table.c.id],
            set_={"state": people, "updated_at": sa.func.now()},
            where=table.c.profile_id == owner,
        )
    )


def member(people, key, uid):
    alias = digest(f"{key}:{uid}")
    if alias not in people:
        if len(people) >= 32:
            raise HTTPException(409, "This group is full.")
        people[alias] = {
            "name": f"Guest {len(people) + 1}",
            "ready": False,
            "items": 0,
            "total": 0,
        }
    return people[alias]


def lock_profiles(conn, ids):
    p = db.profiles
    return {
        r.id: r
        for r in conn.execute(
            sa.select(p).where(p.c.id.in_(ids)).order_by(p.c.id).with_for_update()
        )
    }


@router.post("")
def invite(user: User):
    key = secrets.token_urlsafe(32)
    with db.engine().begin() as conn:
        lock_profiles(conn, [user.id])
        save(conn, user.id, {})
        conn.execute(links.delete().where(links.c.profile_id == user.id))
        conn.execute(
            links.insert().values(
                profile_id=user.id,
                digest=digest(key),
                expires=sa.func.now() + timedelta(hours=1),
            )
        )
    return {"invite": key}


@router.delete("")
def revoke(user: User):
    with db.engine().begin() as conn:
        lock_profiles(conn, [user.id])
        save(conn, user.id, {})
        conn.execute(links.delete().where(links.c.profile_id == user.id))
    return {"revoked": True}


class Contribution(BaseModel):
    invite: str = Field(max_length=100)
    item_id: str = Field(max_length=64)


@router.post("/items")
def contribute(user: User, body: Contribution):
    with db.engine().begin() as conn:
        query = sa.select(links.c.profile_id).where(
            links.c.digest == digest(body.invite),
            links.c.expires > sa.func.clock_timestamp(),
        )
        owner = conn.scalar(query)
        if not owner:
            raise HTTPException(404, "Invite expired or revoked.")
        profiles = lock_profiles(conn, [owner, user.id])
        if conn.scalar(query.with_for_update()) != owner:
            raise HTTPException(404, "Invite expired or revoked.")
        try:
            cart = locked_cart(conn, owner, "add", body.item_id, 1)
        except HTTPException:
            raise HTTPException(
                409, "This dish cannot be added to the host cart."
            ) from None
        added = next(i.dish for i in cart.items if i.dish.id == body.item_id)
        if cart.over_budget or safety.problems([added], profiles[user.id]):
            raise HTTPException(
                409, "Check delivery city, dietary restrictions or group budget."
            )
        people = members(conn, owner)
        guest = member(people, body.invite, user.id)
        guest["items"] += 1
        guest["total"] += added.price_inr
        guest["ready"] = False
        save(conn, owner, people)
    return {"added": True}


class Presence(BaseModel):
    invite: str = Field(min_length=1, max_length=100)
    ready: bool | None = None


@router.post("/room")
def room(user: User, body: Presence):
    # A guest can never enumerate other customers, view the cart or check out.
    with db.engine().begin() as conn:
        query = sa.select(links.c.profile_id).where(
            links.c.digest == digest(body.invite),
            links.c.expires > sa.func.clock_timestamp(),
        )
        owner = conn.scalar(query)
        if not owner:
            raise HTTPException(404, "Invite expired or revoked.")
        if body.ready is not None:
            lock_profiles(conn, [owner])
        if conn.scalar(query.with_for_update(read=True)) != owner:
            raise HTTPException(404, "Invite expired or revoked.")
        people = members(conn, owner)
        if owner == user.id:
            return {"members": list(people.values())}
        guest = member(people, body.invite, user.id)
        if body.ready is not None:
            guest["ready"] = body.ready
            save(conn, owner, people)
        return {
            "ready": guest["ready"],
            "items": guest["items"],
            "total": guest["total"],
        }
