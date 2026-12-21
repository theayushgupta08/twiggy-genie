"""An opt-in, profile-scoped Genie settings document separate from order state."""

from uuid import uuid5, NAMESPACE_URL
import sqlalchemy as sa
from fastapi import APIRouter, Response
from sqlalchemy.dialects.postgresql import insert
from pydantic import BaseModel, Field, ConfigDict
from . import db, identity

router = APIRouter(prefix="/api/preferences")
table = db.chats


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    cuisine: str = Field("", max_length=50)
    restaurant: str = Field("", max_length=80)
    avoid: str = Field("", max_length=150)
    spice: int | None = Field(None, ge=0, le=5)


def key(uid):
    return uuid5(NAMESPACE_URL, f"twiggy:preferences:{uid}")


def query(uid):
    return sa.select(table.c.state).where(
        table.c.id == key(uid), table.c.profile_id == uid
    )


@router.get("")
def read(user: identity.User, response: Response) -> Preferences:
    response.headers["Cache-Control"] = "no-store"
    with db.engine().connect() as conn:
        return Preferences.model_validate(conn.scalar(query(user.id)) or {})


@router.put("", dependencies=identity.browser)
def remember(user: identity.User, body: Preferences) -> Preferences:
    data = body.model_dump()
    with db.engine().begin() as conn:
        stmt = insert(table).values(
            id=key(user.id),
            profile_id=user.id,
            state=data,
            turns=[],
            updated_at=sa.func.now(),
        )
        conn.execute(
            stmt.on_conflict_do_update(
                index_elements=[table.c.id],
                set_={"state": data, "updated_at": sa.func.now()},
                where=table.c.profile_id == user.id,
            )
        )
    return body


@router.delete("", dependencies=identity.browser)
def forget(user: identity.User):
    with db.engine().begin() as conn:
        conn.execute(
            table.delete().where(
                table.c.id == key(user.id), table.c.profile_id == user.id
            )
        )
    return Preferences()


def rank(dish, settings):
    """Soft preferences only rank already eligible dishes."""
    name = dish["name"].casefold()
    dislike = any(
        x.strip().casefold() in name
        for x in settings.get("avoid", "").split(",")
        if x.strip()
    )
    spice = settings.get("spice")
    return (
        dislike,
        dish["restaurant"].casefold() != settings.get("restaurant", "").casefold(),
        dish["cuisine"].casefold() != settings.get("cuisine", "").casefold(),
        abs(dish["spice"] - spice) if spice is not None else 0,
    )
