"""Optional Supabase providers. No admin credential is needed for core ordering."""

import base64
import hashlib
import os
import secrets
from urllib.parse import urlencode
from uuid import UUID

import httpx
import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr, Field, SecretStr

from . import db, identity

router = APIRouter(prefix="/api/account")


def settings():
    return {
        "email": os.getenv("AUTH_EMAIL_DELIVERY") == "1",
        "google": os.getenv("AUTH_GOOGLE") == "1"
        and os.getenv("PUBLIC_ORIGIN", "").startswith("https://"),
        "delete": bool(os.getenv("SUPABASE_SERVICE_ROLE_KEY")),
    }


@router.get("/options")
def options(response: Response):
    response.headers["Cache-Control"] = "no-store"
    return settings()


class Address(BaseModel):
    email: EmailStr


class Reset(Address):
    code: SecretStr = Field(min_length=6, max_length=12)
    password: SecretStr = Field(min_length=8, max_length=128)


def auth_url():
    url = os.getenv("SUPABASE_AUTH_URL", "").rstrip("/")
    if not url:
        raise HTTPException(503, "Authentication unavailable.")
    return url


def upstream(path, body, method="POST", token=None, admin=False):
    key = os.getenv(
        "SUPABASE_SERVICE_ROLE_KEY" if admin else "SUPABASE_PUBLISHABLE_KEY"
    )
    headers = {"apikey": key} if key else {}
    if admin:
        token = key
    if token:
        headers["Authorization"] = "Bearer " + token
    try:
        r = httpx.request(
            method, auth_url() + path, json=body, headers=headers, timeout=12
        )
        if r.status_code == 429:
            raise HTTPException(429, "Too many requests. Try again later.")
        if not r.is_success:
            raise HTTPException(400, "Check your details or request a new code.")
        return r.json() if r.content else {}
    except (httpx.HTTPError, ValueError):
        raise HTTPException(503, "Authentication service unavailable.") from None


@router.post("/email/{purpose}", dependencies=identity.browser)
def email(purpose: str, body: Address):
    if purpose not in ("recover", "resend") or not settings()["email"]:
        raise HTTPException(404, "Email delivery is unavailable.")
    data = {"email": str(body.email)}
    if purpose == "resend":
        data["type"] = "signup"
    try:
        upstream("/" + purpose, data)
    except HTTPException as exc:
        if exc.status_code != 400:
            raise
    return {"status": "requested"}


@router.post("/reset", dependencies=identity.browser)
def reset(body: Reset):
    if not settings()["email"]:
        raise HTTPException(404, "Recovery is unavailable.")
    session = upstream(
        "/verify",
        {
            "type": "recovery",
            "token": body.code.get_secret_value(),
            "email": str(body.email),
        },
    )
    if not session.get("access_token"):
        raise HTTPException(400, "Invalid recovery code.")
    account = upstream(
        "/user",
        {"password": body.password.get_secret_value()},
        "PUT",
        token=session["access_token"],
    )
    with db.engine().begin() as conn:
        owned = sa.select(db.profiles.c.id).where(
            db.profiles.c.auth_id == UUID(account["id"])
        )
        conn.execute(db.sessions.delete().where(db.sessions.c.profile_id.in_(owned)))
    return {"status": "changed"}


@router.get("/google")
def google():
    if not settings()["google"]:
        raise HTTPException(404, "Provider disabled.")
    verifier = secrets.token_urlsafe(48)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .decode()
        .rstrip("=")
    )
    query = urlencode(
        {
            "provider": "google",
            "redirect_to": os.environ["PUBLIC_ORIGIN"].rstrip("/")
            + "/api/account/callback",
            "code_challenge": challenge,
            "code_challenge_method": "s256",
        }
    )
    r = RedirectResponse(
        auth_url() + "/authorize?" + query, 303, headers={"Cache-Control": "no-store"}
    )
    r.set_cookie(
        "twiggy_pkce",
        verifier,
        secure=True,
        httponly=True,
        samesite="lax",
        max_age=600,
        path="/api/account/callback",
    )
    return r


@router.get("/callback")
def callback(request: Request, code: str = ""):
    verifier = request.cookies.get("twiggy_pkce")
    response = RedirectResponse("/", 303, headers={"Cache-Control": "no-store"})
    response.delete_cookie("twiggy_pkce", path="/api/account/callback")
    if not (code and verifier and settings()["google"]):
        raise HTTPException(400, "Please start sign-in again.")
    session = upstream(
        "/token?grant_type=pkce", {"auth_code": code, "code_verifier": verifier}
    )
    if not session.get("access_token"):
        raise HTTPException(400, "Please start sign-in again.")
    identity.start(response, "member", UUID(session["user"]["id"]))
    return response


@router.post("/logout-all", dependencies=identity.browser)
def revoke(user: identity.User, response: Response):
    with db.engine().begin() as conn:
        conn.execute(db.sessions.delete().where(db.sessions.c.profile_id == user.id))
        conn.execute(db.previews.delete().where(db.previews.c.profile_id == user.id))
    response.delete_cookie(identity.COOKIE)
    return {"status": "signed_out"}


class Removal(BaseModel):
    confirm: str = Field(pattern="^DELETE$")
    password: SecretStr | None = None
    email: EmailStr | None = None


@router.delete("", dependencies=identity.browser)
def remove(user: identity.User, body: Removal, response: Response):
    if user.kind == "member":
        if not settings()["delete"] or not body.password or not body.email:
            raise HTTPException(403, "Account removal requires password verification.")
        result = upstream(
            "/token?grant_type=password",
            {"email": str(body.email), "password": body.password.get_secret_value()},
        )
        with db.engine().connect() as conn:
            subject = conn.scalar(
                sa.select(db.profiles.c.auth_id).where(db.profiles.c.id == user.id)
            )
        if (
            not subject
            or not result.get("access_token")
            or result["user"]["id"] != str(subject)
        ):
            raise HTTPException(403, "Account verification failed.")
        upstream("/admin/users/" + str(subject), None, "DELETE", admin=True)
    with db.engine().begin() as conn:
        conn.execute(db.orders.delete().where(db.orders.c.profile_id == user.id))
        conn.execute(db.profiles.delete().where(db.profiles.c.id == user.id))
    response.delete_cookie(identity.COOKIE)
    return {"status": "deleted"}
