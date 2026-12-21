"""An invite grants one capability: contribute a dish to the host cart."""

import secrets
from datetime import timedelta
from hashlib import sha256

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import db, safety
from .cart import locked_cart
from .identity import User, browser

router = APIRouter(prefix="/api/groups", dependencies=browser)
links = db.invites


def digest(key):
    return sha256(key.encode()).hexdigest()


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
    return {"added": True}
