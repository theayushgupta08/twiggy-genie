"""One active checkout review per user. Placement must consume it in its transaction."""

import secrets
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

from .cart import Cart, locked_cart
from .db import engine, previews
from .identity import User, browser, digest
from .safety import approvals

router = APIRouter(prefix="/api/checkout", dependencies=browser)
Step = Literal["above_budget", "high_value"]


class Review(BaseModel):
    cart: Cart
    confirmation_id: str
    expires_at: datetime
    required_approval: Step | None


class Approval(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmation_id: str = Field(min_length=1, max_length=128)
    approve: Step


def snapshot(cart):
    return digest(cart.model_dump_json())


def fail():
    raise HTTPException(409, "Invalid or expired review. Preview the cart again.")


def issue(conn, uid, cart, step, expires_at):
    token = secrets.token_urlsafe(32)
    conn.execute(previews.delete().where(previews.c.profile_id == uid))
    conn.execute(
        previews.insert().values(
            profile_id=uid,
            token_digest=digest(token),
            snapshot_digest=snapshot(cart),
            step=step,
            expires_at=expires_at,
        )
    )
    steps = approvals(cart.total_inr, cart.budget_inr)
    return Review(
        cart=cart,
        confirmation_id=token,
        expires_at=expires_at,
        required_approval=steps[step] if step < len(steps) else None,
    )


def verify(conn, uid, confirmation_id):
    cart = locked_cart(conn, uid)
    row = conn.execute(
        sa.select(previews)
        .where(
            previews.c.profile_id == uid,
            previews.c.token_digest == digest(confirmation_id),
            previews.c.expires_at > sa.func.clock_timestamp(),
        )
        .with_for_update()
    ).one_or_none()
    if not row or not cart.items or row.snapshot_digest != snapshot(cart):
        fail()
    steps = approvals(cart.total_inr, cart.budget_inr)
    return cart, row, steps[row.step] if row.step < len(steps) else None


def consume(conn, uid: UUID, confirmation_id: str) -> Cart:
    """Call inside the same transaction as the future order insert and cart clear."""
    cart, _, pending = verify(conn, uid, confirmation_id)
    if pending:
        raise HTTPException(409, "Additional approval required.")
    conn.execute(previews.delete().where(previews.c.profile_id == uid))
    return cart


@router.post("/preview")
def preview(user: User, response: Response) -> Review:
    response.headers["Cache-Control"] = "no-store"
    with engine().begin() as conn:
        cart = locked_cart(conn, user.id)
        if not cart.items:
            raise HTTPException(409, "Add a dish before previewing.")
        now = conn.scalar(sa.select(sa.func.clock_timestamp()))
        return issue(conn, user.id, cart, 0, now + timedelta(minutes=5))


@router.post("/approve")
def approve(user: User, body: Approval, response: Response) -> Review:
    response.headers["Cache-Control"] = "no-store"
    with engine().begin() as conn:
        cart, row, pending = verify(conn, user.id, body.confirmation_id)
        if not pending or body.approve != pending:
            fail()
        return issue(conn, user.id, cart, row.step + 1, row.expires_at)
