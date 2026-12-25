"""Supabase handles credentials. Twiggy issues independent, revocable sessions."""

import hashlib
import os
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID, uuid4

import httpx
import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator
from sqlalchemy.dialects.postgresql import insert

from .db import engine, previews, profiles, sessions
from .safety import listed
from .synthetic import CITIES

router = APIRouter(prefix="/api")
COOKIE = "twiggy_session"
# Marks tokens given to connected apps. They open /mcp and nothing else.
OAUTH = "tgo_"
HOUR = 3600


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[Annotated[str, Field(min_length=1, max_length=64)]] = Field(
        max_length=64
    )
    city: str = Field(min_length=1, max_length=80)
    budget: int = Field(strict=True, gt=0, le=2_147_483_647)
    address: str = Field(default="", max_length=500)

    @field_validator("diet", mode="before")
    @classmethod
    def known_diet(cls, value):
        """Accept the dataset and everyday spellings of the same four diets."""
        if not isinstance(value, str):
            return value
        name = value.casefold().replace("-", "").replace("_", "").replace(" ", "")
        return {
            "vegetarian": "veg",
            "nonvegetarian": "nonveg",
            "egg": "eggetarian",
        }.get(name, name)

    @field_validator("allergens")
    @classmethod
    def normalize(cls, values):
        return listed(values)

    @field_validator("city")
    @classmethod
    def canonical(cls, value):
        if value.casefold() == "bangalore":
            return "Bengaluru"
        return next((c for c in CITIES if c.casefold() == value.casefold()), value)


class TokenProfile(Profile):
    """A test token may leave out what a saved profile must state."""

    allergens: list[Annotated[str, Field(min_length=1, max_length=64)]] = Field(
        default_factory=list, max_length=64
    )
    budget: int = Field(default=500, strict=True, gt=0, le=2_147_483_647)


class Credentials(BaseModel):
    remember: bool = False
    email: EmailStr
    password: SecretStr = Field(min_length=8, max_length=128)


class Token(BaseModel):
    token: str


class Account(Profile):
    kind: Literal["demo", "member", "eval"]


class Principal(Account):
    id: UUID
    digest: str


def digest(token: str):
    return hashlib.sha256(token.encode()).hexdigest()


def issue(profile: Profile, kind: str, ttl: int, auth_id: UUID | None = None):
    token = secrets.token_urlsafe(32)
    with engine().begin() as conn:
        stmt = insert(profiles).values(
            id=uuid4(), auth_id=auth_id, kind=kind, **profile.model_dump()
        )
        if auth_id:
            stmt = stmt.on_conflict_do_nothing(index_elements=["auth_id"])
        uid = conn.scalar(stmt.returning(profiles.c.id))
        if uid is None:
            uid = conn.scalar(
                sa.select(profiles.c.id).where(profiles.c.auth_id == auth_id)
            )
        conn.execute(
            sessions.insert().values(
                digest=digest(token),
                profile_id=uid,
                expires_at=datetime.now(UTC) + timedelta(seconds=ttl),
            )
        )
    return token


def current(request: Request) -> Principal:
    auth = request.headers.get("authorization")
    if auth is not None:
        scheme, _, raw = auth.partition(" ")
        token = raw if scheme.lower() == "bearer" else ""
    else:
        token = request.cookies.get(COOKIE, "")
    if token.startswith(OAUTH) and request.url.path != "/mcp":
        token = ""
    if token and len(token) <= 128:
        stmt = (
            sa.select(profiles, sessions.c.digest)
            .join(sessions)
            .where(
                sessions.c.digest == digest(token),
                sessions.c.expires_at > sa.func.now(),
            )
        )
        with engine().connect() as conn:
            row = conn.execute(stmt).mappings().first()
        if row:
            return Principal(**{k: row[k] for k in Principal.model_fields})
    raise HTTPException(
        401, "Invalid or expired session", headers={"WWW-Authenticate": "Bearer"}
    )


User = Annotated[Principal, Depends(current)]


def require_browser_header(request: Request):
    if (
        "authorization" not in request.headers
        and request.headers.get("x-twiggy") != "web"
    ):
        raise HTTPException(403, "Missing browser request header")


browser = [Depends(require_browser_header)]


# The second address is an earlier name that existing clients may still call.
@router.post("/test-token")
@router.post("/eval/token", include_in_schema=False)
def test_token(profile: TokenProfile, response: Response) -> Token:
    response.headers["Cache-Control"] = "no-store"
    return Token(token=issue(profile, "eval", 24 * HOUR))


@router.get("/profile")
def read_profile(user: User, response: Response) -> Account:
    response.headers["Cache-Control"] = "no-store"
    return Account.model_validate(user.model_dump(include=set(Account.model_fields)))


@router.put("/profile", dependencies=browser)
def update_profile(user: User, profile: Profile) -> Account:
    if profile.city not in CITIES:
        # Saving it would leave the customer with no restaurants and no reason.
        raise HTTPException(422, "Choose one of the delivery cities.")
    with engine().begin() as conn:
        conn.execute(
            profiles.update()
            .where(profiles.c.id == user.id)
            .values(**profile.model_dump())
        )
        conn.execute(previews.delete().where(previews.c.profile_id == user.id))
    return Account(kind=user.kind, **profile.model_dump())


class DeliveryAddress(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    address: str = Field(min_length=1, max_length=500)


@router.patch("/profile/address", dependencies=browser)
def save_address(user: User, body: DeliveryAddress) -> Account:
    with engine().begin() as conn:
        row = (
            conn.execute(
                profiles.update()
                .where(profiles.c.id == user.id)
                .values(address=body.address)
                .returning(*[profiles.c[k] for k in Account.model_fields])
            )
            .mappings()
            .one()
        )
        conn.execute(previews.delete().where(previews.c.profile_id == user.id))
    return Account.model_validate(row)


def start(
    response: Response, kind: str, subject: UUID | None = None, remember: bool = False
):
    ttl = HOUR if kind == "demo" else (7 * 24 if remember else 12) * HOUR
    initial = Profile(city="Bengaluru", diet="veg", budget=500, allergens=[])
    token = issue(initial, kind, ttl, subject)
    response.set_cookie(
        COOKIE,
        token,
        max_age=ttl,
        httponly=True,
        samesite="lax",
        secure=os.getenv("COOKIE_SECURE", "true") != "false",
    )
    return {"status": "signed_in"}


@router.post("/auth/demo", dependencies=browser)
def demo(response: Response):
    return start(response, "demo")


@router.post("/auth/logout", dependencies=browser)
def logout(user: User, response: Response):
    with engine().begin() as conn:
        conn.execute(sessions.delete().where(sessions.c.digest == user.digest))
    response.delete_cookie(COOKIE)
    return {"status": "signed_out"}


@router.post("/auth/{action}", dependencies=browser)
def authenticate(
    action: Literal["signup", "login"], body: Credentials, response: Response
):
    url = os.getenv("SUPABASE_AUTH_URL", "").rstrip("/")
    if not url:
        raise HTTPException(503, "Email sign-in is unavailable")
    key = os.getenv("SUPABASE_PUBLISHABLE_KEY")
    path = "/signup" if action == "signup" else "/token?grant_type=password"
    try:
        result = httpx.post(
            url + path,
            trust_env=url != "http://auth:9999",
            headers={"apikey": key} if key else {},
            json={
                "email": str(body.email),
                "password": body.password.get_secret_value(),
            },
            timeout=10,
        )
        if result.status_code == 429:
            raise HTTPException(429, "Please wait before trying again")
        if 400 <= result.status_code < 500:
            raise HTTPException(
                400, "Check your email, password and confirmation status"
            )
        result.raise_for_status()
        data = result.json()
        if action == "signup" and not data.get("access_token"):
            return {"status": "confirm_email"}
        if not data.get("access_token"):
            raise ValueError("Missing session")
        subject = UUID(data["user"]["id"])
    except (httpx.HTTPError, KeyError, ValueError, TypeError):
        raise HTTPException(503, "Email sign-in is unavailable") from None
    return start(response, "member", subject, body.remember)
