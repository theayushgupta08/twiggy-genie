"""Transactional simulated orders. Lifecycle is derived from the database clock."""

import asyncio
from datetime import datetime
from typing import Literal
from uuid import UUID, uuid4

import sqlalchemy as sa
from fastapi import BackgroundTasks, APIRouter, HTTPException, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from . import db, push
from .cart import Cart, locked_cart
from .identity import User, browser
from .review import consume

router = APIRouter(prefix="/api/orders")
Status = Literal[
    "PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED"
]
STAGES: tuple[Status, ...] = (
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
)


class Placement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmation_id: str = Field(min_length=1, max_length=128)


class Order(BaseModel):
    order_id: UUID
    status: Status
    placed_at: datetime
    cancelled_at: datetime | None
    cart: Cart


def stage(seconds: float) -> Status:
    return STAGES[min(4, max(0, int(seconds // 30)))]


@router.post("", dependencies=browser)
def submit(user: User, body: Placement, background: BackgroundTasks) -> Order:
    order = place(user, body)
    background.add_task(push.follow, user, order.order_id)
    return order


def place(user: User, body: Placement) -> Order:
    with db.engine().begin() as conn:
        cart = consume(conn, user.id, body.confirmation_id)
        address = conn.scalar(
            sa.select(db.profiles.c.address).where(db.profiles.c.id == user.id)
        )
        order_id = uuid4()
        now = conn.scalar(sa.select(sa.func.clock_timestamp()))
        conn.execute(
            db.orders.insert().values(
                id=order_id,
                profile_id=user.id,
                cart_revision=cart.revision,
                address=address,
                snapshot=cart.model_dump(mode="json"),
                placed_at=now,
            )
        )
        locked_cart(conn, user.id, "clear")
        return Order(
            order_id=order_id,
            status="PLACED",
            placed_at=now,
            cancelled_at=None,
            cart=cart,
        )


def read_order(user, order_id, cancel=False):
    table = db.orders
    with db.engine().begin() as conn:
        owned = sa.and_(table.c.id == order_id, table.c.profile_id == user.id)
        query = sa.select(table).where(owned)
        row = conn.execute(query.with_for_update() if cancel else query).one_or_none()
        if not row:
            raise HTTPException(404, "Order not found.")
        now = conn.scalar(sa.select(sa.func.clock_timestamp()))
        current = stage((now - row.placed_at).total_seconds())
        cancelled = row.cancelled_at
        if cancel and not cancelled:
            if current not in ("PLACED", "ACCEPTED"):
                raise HTTPException(
                    409, "Cancellation is closed once preparation starts."
                )
            conn.execute(table.update().where(owned).values(cancelled_at=now))
            cancelled = now
        return Order(
            order_id=row.id,
            status="CANCELLED" if cancelled else current,
            placed_at=row.placed_at,
            cancelled_at=cancelled,
            cart=row.snapshot,
        )


@router.get("/{order_id}")
def track(user: User, order_id: UUID) -> Order:
    return read_order(user, order_id)


@router.post("/{order_id}/cancel", dependencies=browser)
def cancel(user: User, order_id: UUID, background: BackgroundTasks) -> Order:
    result = read_order(user, order_id, True)
    background.add_task(push.follow, user, order_id, True)
    return result


class History(BaseModel):
    orders: list[Order]


def recent(user, limit=30) -> History:
    t = db.orders
    with db.engine().connect() as conn:
        rows = conn.execute(
            sa.select(t)
            .where(t.c.profile_id == user.id)
            .order_by(t.c.placed_at.desc())
            .limit(limit)
        ).all()
        now = conn.scalar(sa.select(sa.func.clock_timestamp()))
    return History(
        orders=[
            Order(
                order_id=r.id,
                placed_at=r.placed_at,
                cancelled_at=r.cancelled_at,
                cart=r.snapshot,
                status="CANCELLED"
                if r.cancelled_at
                else stage((now - r.placed_at).total_seconds()),
            )
            for r in rows
        ]
    )


@router.get("")
def history(user: User, response: Response) -> History:
    response.headers["Cache-Control"] = "no-store"
    return recent(user)


@router.get("/{order_id}/events")
async def events(user: User, order_id: UUID):
    """Check ownership before sending headers. EventSource reconnects after 24s."""
    first = await run_in_threadpool(read_order, user, order_id)

    async def updates():
        order = first
        previous = None
        for tick in range(12):
            if tick:
                await asyncio.sleep(2)
                order = await run_in_threadpool(read_order, user, order_id)
            if order.status != previous:
                previous = order.status
                yield f"data: {previous}\n\n"
                if previous in ("DELIVERED", "CANCELLED"):
                    return
            elif tick % 5 == 0:
                yield ": heartbeat\n\n"

    return StreamingResponse(
        updates(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@router.post("/{order_id}/reorder", dependencies=browser)
def reorder(user: User, order_id: UUID) -> Cart:
    """Rebuild an empty cart at current prices. Never reuse a confirmation."""
    order = read_order(user, order_id)
    with db.engine().begin() as conn:
        cart = locked_cart(conn, user.id)
        if cart.items:
            raise HTTPException(409, "Clear your current cart before reordering.")
        for item in order.cart.items:
            cart = locked_cart(
                conn,
                user.id,
                "add",
                item.dish.id,
                item.quantity,
                order.cart.max_total_inr,
            )
        return cart
