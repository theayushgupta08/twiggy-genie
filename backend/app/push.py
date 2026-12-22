"""Opt-in Web Push for short deliveries. Notification failure never rolls back an order."""

import asyncio
import base64
import json
import logging
import time
import re
from uuid import UUID, uuid5, NAMESPACE_URL

import requests
import sqlalchemy as sa
from cryptography.hazmat.primitives import serialization
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field, field_validator
from py_vapid import Vapid
from pywebpush import webpush, WebPushException
from sqlalchemy.dialects.postgresql import insert
from starlette.concurrency import run_in_threadpool

from . import db, identity

router = APIRouter(prefix="/api/push", dependencies=identity.browser)
table = db.chats
log = logging.getLogger("twiggy.delivery")

# Restrict outbound HTTPS to known push gateways. Redirects are disabled below.
GATEWAY = re.compile(
    r"https://(?:fcm\.googleapis\.com/(?:fcm/send|wp)/|updates\.push\.services\.mozilla\.com/wpush/v[12]/|web\.push\.apple\.com/|[a-z0-9-]+\.notify\.windows\.com/)[A-Za-z0-9_:.%?=&/+-]+"
)


class Keys(BaseModel):
    p256dh: str = Field(pattern=r"^[\w-]{87}=?$")
    auth: str = Field(pattern=r"^[\w-]{22}={0,2}$")


class Subscription(BaseModel):
    endpoint: str = Field(max_length=2048)
    keys: Keys

    @field_validator("endpoint")
    @classmethod
    def validate_gateway(cls, value):
        if not GATEWAY.fullmatch(value) or ".." in value:
            raise ValueError("Unsupported notification service")
        return value


def doc(uid):
    return uuid5(NAMESPACE_URL, f"twiggy:push:{uid}")


def query(uid):
    return sa.select(table.c.state).where(
        table.c.id == doc(uid), table.c.profile_id == uid
    )


def save(conn, uid, state):
    stmt = insert(table).values(
        id=doc(uid), profile_id=uid, turns=[], state=state, updated_at=sa.func.now()
    )
    conn.execute(
        stmt.on_conflict_do_update(
            index_elements=[table.c.id],
            set_={"state": state, "updated_at": sa.func.now()},
            where=table.c.profile_id == uid,
        )
    )


def locked(conn, uid):
    conn.execute(
        sa.select(db.profiles.c.id).where(db.profiles.c.id == uid).with_for_update()
    )
    return conn.scalar(query(uid))


@router.post("/key")
def key(user: identity.User):
    with db.engine().begin() as conn:
        state = locked(conn, user.id)
        if not state:
            vapid = Vapid()
            vapid.generate_keys()
            raw = vapid.public_key.public_bytes(
                serialization.Encoding.X962,
                serialization.PublicFormat.UncompressedPoint,
            )
            state = {
                "public": base64.urlsafe_b64encode(raw).decode().rstrip("="),
                "private": vapid.private_pem().decode(),
                "devices": {},
            }
            save(conn, user.id, state)
        return {"public": state["public"], "enabled": user.digest in state["devices"]}


@router.put("")
def subscribe(user: identity.User, body: Subscription, background: BackgroundTasks):
    with db.engine().begin() as conn:
        state = locked(conn, user.id)
        if not state:
            raise HTTPException(409, "Request notification setup first.")
        devices = {
            k: v for k, v in state["devices"].items() if v["endpoint"] != body.endpoint
        }
        devices[user.digest] = body.model_dump()
        state["devices"] = dict(list(devices.items())[-5:])
        save(conn, user.id, state)
    background.add_task(start_active, user)
    return {"enabled": True}


async def start_active(user):
    from .orders import recent, STAGES

    rows = await run_in_threadpool(recent, user, 10)
    await asyncio.gather(
        *(follow(user, o.order_id) for o in rows.orders if o.status in STAGES[:-1])
    )


@router.get("")
def options(user: identity.User):
    with db.engine().connect() as conn:
        state = conn.scalar(query(user.id))
        return {"enabled": bool(state and user.digest in state["devices"])}


@router.post("/watching")
def watching(user: identity.User, visible: bool):
    with db.engine().begin() as conn:
        state = locked(conn, user.id)
        if state and user.digest in state["devices"]:
            state["devices"][user.digest]["watching"] = (
                time.time() + 17 if visible else 0
            )
            save(conn, user.id, state)
    return {"ok": True}


def begin(uid, oid, cancelled):
    with db.engine().begin() as conn:
        state = locked(conn, uid)
        if not state or not state["devices"]:
            return False
        seen = state.get("jobs", [])
        job = str(oid) + ("-cancel" if cancelled else "")
        if job in seen:
            return False
        state["jobs"] = (seen + [job])[-32:]
        save(conn, uid, state)
        return True


def forget(uid, digest, endpoint=None):
    with db.engine().begin() as conn:
        state = locked(conn, uid)
        if (
            state
            and digest in state["devices"]
            and (endpoint is None or state["devices"][digest]["endpoint"] == endpoint)
        ):
            del state["devices"][digest]
            save(conn, uid, state)


@router.delete("")
def disable(user: identity.User):
    forget(user.id, user.digest)
    return {"enabled": False}


class Direct(requests.Session):
    def post(self, *args, **kwargs):
        kwargs["allow_redirects"] = False
        return super().post(*args, **kwargs)


def recipients(uid):
    with db.engine().connect() as conn:
        state = conn.scalar(query(uid))
        if not state or not state["devices"]:
            return None
        t = db.sessions
        sessions = set(
            conn.scalars(
                sa.select(t.c.digest).where(
                    t.c.profile_id == uid, t.c.expires_at > sa.func.now()
                )
            )
        )
        devices = {k: v for k, v in state["devices"].items() if k in sessions}
        return (state["private"], devices) if devices else None


def send(uid, digest, subscription, pem, oid, status):
    if subscription.get("watching", 0) > time.time():
        return
    try:
        with Direct() as transport:
            webpush(
                subscription_info=subscription,
                data=json.dumps({"id": str(oid), "status": status}),
                vapid_private_key=Vapid.from_pem(pem.encode()),
                vapid_claims={"sub": "https://twiggy-genie-seven.vercel.app"},
                ttl=45,
                timeout=5,
                requests_session=transport,
            )
    except WebPushException as e:
        if e.response is not None and e.response.status_code in (404, 410):
            forget(uid, digest, subscription["endpoint"])
        log.warning("Push gateway did not accept notification")
    except Exception:
        log.warning("Notification transport unavailable")


async def follow(user, order_id, cancelled=False):
    """Use the request's post-response lifetime. Hold no DB connections while waiting."""
    from .orders import read_order, STAGES

    try:
        oid = UUID(str(order_id))
        if not await run_in_threadpool(begin, user.id, oid, cancelled):
            return
        initial = await run_in_threadpool(read_order, user, oid)
        previous = "PLACED" if cancelled else initial.status
        if previous in ("CANCELLED", "DELIVERED"):
            return
        for _ in range(28):
            if not cancelled:
                await asyncio.sleep(5)
            row = await run_in_threadpool(read_order, user, oid)
            if (row.status == "CANCELLED") != cancelled:
                return
            if previous == row.status:
                continue
            target = await run_in_threadpool(recipients, user.id)
            if not target:
                return
            pem, devices = target
            await asyncio.gather(
                *(
                    run_in_threadpool(send, user.id, digest, sub, pem, oid, row.status)
                    for digest, sub in devices.items()
                )
            )
            previous = row.status
            if cancelled or row.status == STAGES[-1]:
                return
    except Exception:
        log.warning("Delivery alerts interrupted")
