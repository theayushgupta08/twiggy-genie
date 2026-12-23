"""OAuth 2.1 sign-in for MCP clients such as ChatGPT and Claude.

Registration is open and stores nothing: the client_id carries the app's name and
a fingerprint of each redirect address. Clients are public, so PKCE is required.
Codes and refresh tokens are rows in the sessions table, keyed by a digest that
includes everything they are bound to. A NUL keeps those digests from ever
matching a token sent in a header.
"""

import base64
import hashlib
import json
import os
import secrets
from datetime import timedelta
from typing import Annotated, Literal
from urllib.parse import parse_qs, urlencode, urlsplit

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .db import engine, profiles, sessions
from .identity import HOUR, OAUTH, User, browser, digest

router = APIRouter()
OPEN = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "*",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
}
LOOPBACK = {"localhost", "127.0.0.1", "::1"}
SCOPE = "orders"


def allowlist(name, defaults):
    return [v.strip() for v in os.getenv(name, defaults).split(",") if v.strip()]


def allowed_hosts():
    hosts = allowlist("MCP_HOSTS", "localhost:*,127.0.0.1:*,[::1]:*")
    # Use the deployment platform's own hostname, never a client-supplied header.
    production = os.getenv("VERCEL_PROJECT_PRODUCTION_URL")
    if os.getenv("VERCEL_ENV") == "production" and production:
        hosts.append(production)
    return hosts


def origin(request: Request):
    """The public address, trusting the Host header only when it is allowed."""
    host = request.headers.get("host", "")
    known = any(
        host == h or (h.endswith(":*") and host.startswith(h[:-1]))
        for h in allowed_hosts()
    )
    if not known:
        raise HTTPException(400, "Unknown host")
    local = urlsplit("//" + host).hostname in LOOPBACK
    return ("http://" if local else "https://") + host


def challenge(request: Request):
    """Tell a client without a valid token where to sign in."""
    try:
        where = origin(request) + "/.well-known/oauth-protected-resource/mcp"
    except HTTPException:
        return {"WWW-Authenticate": "Bearer"}
    return {"WWW-Authenticate": f'Bearer resource_metadata="{where}", scope="{SCOPE}"'}


def failure(code, detail, status=400):
    return JSONResponse(
        {"error": code, "error_description": detail}, status, headers=OPEN
    )


def fingerprint(uri: str):
    """Accept HTTPS, this computer and Cursor. Anything else is refused."""
    parts = urlsplit(uri)
    host = parts.hostname
    if len(uri) > 2000 or parts.fragment or parts.username or not host:
        raise ValueError("Unsupported redirect address")
    if parts.scheme == "http" and host in LOOPBACK:
        # Native apps listen on a different port each time.
        uri = f"http://{host}{parts.path}?{parts.query}"
    elif parts.scheme not in {"https", "cursor"}:
        raise ValueError("Unsupported redirect address")
    return encode(hashlib.sha256(uri.encode()).digest()[:12])


def encode(raw: bytes):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def client_name(client_id: str, redirect_uri: str):
    """Read a client_id and check that it registered this redirect address."""
    try:
        prefix, name, *known = client_id.split(".")
        if prefix != "tg" or fingerprint(redirect_uri) not in known:
            raise ValueError
        return base64.urlsafe_b64decode(name + "=" * (-len(name) % 4)).decode()
    except ValueError:
        raise HTTPException(400, "This app is not registered correctly.") from None


def bound(purpose, *values):
    return digest("\0" + json.dumps([purpose, *values]))


@router.get("/.well-known/oauth-protected-resource")
@router.get("/.well-known/oauth-protected-resource/mcp")
def resource_metadata(request: Request):
    base = origin(request)
    return JSONResponse(
        {
            "resource": base + "/mcp",
            "resource_name": "Twiggy Genie",
            "authorization_servers": [base],
            "bearer_methods_supported": ["header"],
            "scopes_supported": [SCOPE],
        },
        headers=OPEN,
    )


@router.get("/.well-known/oauth-authorization-server")
def server_metadata(request: Request):
    base = origin(request)
    return JSONResponse(
        {
            "issuer": base,
            "authorization_endpoint": base + "/connect",
            "token_endpoint": base + "/api/oauth/token",
            "registration_endpoint": base + "/api/oauth/register",
            "response_types_supported": ["code"],
            "response_modes_supported": ["query"],
            "grant_types_supported": ["authorization_code", "refresh_token"],
            "token_endpoint_auth_methods_supported": ["none"],
            "code_challenge_methods_supported": ["S256"],
            "scopes_supported": [SCOPE],
            "authorization_response_iss_parameter_supported": True,
        },
        headers=OPEN,
    )


@router.options("/.well-known/{path:path}")
@router.options("/api/oauth/register")
@router.options("/api/oauth/token")
def preflight(path: str = ""):
    return JSONResponse(None, headers=OPEN)


@router.post("/api/oauth/register")
async def register(request: Request):
    body = await request.body()
    try:
        data = json.loads(body) if len(body) <= 16384 else None
        uris = data["redirect_uris"]
        if not isinstance(uris, list) or not 1 <= len(uris) <= 12:
            raise ValueError
        known = [fingerprint(uri) for uri in uris]
    except (ValueError, TypeError, KeyError, AttributeError):
        return failure("invalid_redirect_uri", "Send valid HTTPS redirect_uris.")
    name = data.get("client_name")
    name = name if isinstance(name, str) else ""
    name = "".join(c for c in name if c.isprintable()).strip()[:40]
    return JSONResponse(
        {
            "client_id": ".".join(["tg", encode(name.encode()), *known]),
            "client_name": name,
            "redirect_uris": uris,
            "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"],
            "token_endpoint_auth_method": "none",
            "scope": SCOPE,
        },
        201,
        headers={**OPEN, "Cache-Control": "no-store"},
    )


class Grant(BaseModel):
    response_type: Literal["code"]
    client_id: str = Field(max_length=400)
    redirect_uri: str = Field(max_length=2000)
    code_challenge: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")
    code_challenge_method: Literal["S256"]
    state: str | None = Field(None, max_length=4000)
    resource: str | None = Field(None, max_length=2000)


def check(grant: Grant, request: Request):
    name = client_name(grant.client_id, grant.redirect_uri)
    if not ours(grant.resource, request):
        raise HTTPException(400, "This app asked for a different service.")
    return name


def ours(resource, request):
    base = origin(request)
    return resource is None or resource.rstrip("/") in {base, base + "/mcp"}


class Asking(BaseModel):
    name: str
    returns_to: str


@router.get("/api/oauth/request")
def asking(grant: Annotated[Grant, Query()], request: Request) -> Asking:
    """What the consent page shows. The address matters: anyone can pick a name."""
    name = check(grant, request)
    parts = urlsplit(grant.redirect_uri)
    if parts.scheme == "cursor":
        where = "Cursor on this device"
    elif parts.hostname in LOOPBACK:
        where = "an app on this device"
    else:
        where = parts.hostname
    return Asking(name=name, returns_to=where)


@router.post("/api/oauth/approve", dependencies=browser)
def approve(grant: Grant, user: User, request: Request):
    check(grant, request)
    code = secrets.token_urlsafe(32)
    with engine().begin() as conn:
        conn.execute(
            sessions.insert().values(
                digest=bound(
                    "code",
                    code,
                    grant.client_id,
                    grant.redirect_uri,
                    grant.code_challenge,
                ),
                profile_id=user.id,
                expires_at=sa.func.now() + timedelta(minutes=2),
            )
        )
    answer = {"code": code, "iss": origin(request)}
    if grant.state is not None:
        answer["state"] = grant.state
    joint = "&" if urlsplit(grant.redirect_uri).query else "?"
    return {"redirect": grant.redirect_uri + joint + urlencode(answer)}


def exchange(form, request):
    client = form.get("client_id", "")
    if not ours(form.get("resource"), request):
        return failure("invalid_target", "Unknown resource.")
    with engine().begin() as conn:
        if form.get("grant_type") == "authorization_code":
            verifier = form.get("code_verifier", "")
            proof = encode(hashlib.sha256(verifier.encode()).digest())
            key = bound(
                "code",
                form.get("code", ""),
                client,
                form.get("redirect_uri", ""),
                proof,
            )
            # Deleting the row makes the code work once.
            uid = conn.scalar(
                sessions.delete()
                .where(sessions.c.digest == key, sessions.c.expires_at > sa.func.now())
                .returning(sessions.c.profile_id)
            )
        elif form.get("grant_type") == "refresh_token":
            key = bound("refresh", form.get("refresh_token", ""), client)
            # The old token lives one more minute, in case the reply is lost.
            uid = conn.scalar(
                sessions.update()
                .where(sessions.c.digest == key, sessions.c.expires_at > sa.func.now())
                .values(
                    expires_at=sa.func.least(
                        sessions.c.expires_at, sa.func.now() + timedelta(minutes=1)
                    )
                )
                .returning(sessions.c.profile_id)
            )
        else:
            return failure("unsupported_grant_type", "Use a code or refresh token.")
        if uid is None:
            return failure("invalid_grant", "Expired or already used. Connect again.")
        demo = conn.scalar(sa.select(profiles.c.kind).where(profiles.c.id == uid))
        demo = demo != "member"
        ttl = (24 if demo else 12) * HOUR
        token = OAUTH + secrets.token_urlsafe(32)
        rows = [(digest(token), ttl)]
        reply = {
            "access_token": token,
            "token_type": "Bearer",
            "expires_in": ttl,
            "scope": SCOPE,
        }
        if not demo:
            # A demo connection ends after a day. Accounts stay connected.
            refresh = secrets.token_urlsafe(32)
            rows.append((bound("refresh", refresh, client), 60 * 24 * HOUR))
            reply["refresh_token"] = refresh
        for key, seconds in rows:
            conn.execute(
                sessions.insert().values(
                    digest=key,
                    profile_id=uid,
                    expires_at=sa.func.now() + timedelta(seconds=seconds),
                )
            )
    return JSONResponse(reply, headers={**OPEN, "Cache-Control": "no-store"})


@router.post("/api/oauth/token")
async def token(request: Request):
    body = await request.body()
    try:
        fields = parse_qs(body.decode(), max_num_fields=20)
    except ValueError:
        return failure("invalid_request", "Send a form body.")
    if len(body) > 16384 or any(len(v) != 1 for v in fields.values()):
        return failure("invalid_request", "Send each field once.")
    form = {k: v[0] for k, v in fields.items()}
    return await run_in_threadpool(exchange, form, request)
