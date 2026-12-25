"""Deleting a chat removes its row. Only its owner can, and nothing else goes."""

from uuid import uuid4

import sqlalchemy as sa
from fastapi.testclient import TestClient

from app import db, genie
from app.main import app


def person():
    client = TestClient(app, base_url="https://testserver", headers={"X-Twiggy": "web"})
    assert client.post("/api/auth/demo", json={}).status_code < 300
    mark = str(uuid4())
    profile = {"city": "Pune", "diet": "veg", "allergens": [], "budget": 500}
    client.put("/api/profile", json={**profile, "address": mark}).raise_for_status()
    with db.engine().connect() as conn:
        found = sa.select(db.profiles.c.id).where(db.profiles.c.address == mark)
        return client, conn.scalars(found).one()


def chat(uid, message="hello"):
    cid, _, state, lease, _ = genie.claim(uid, None)
    genie.save(uid, cid, [{"message": message}], state, lease)
    return cid


def stored(uid):
    with db.engine().connect() as conn:
        return set(
            conn.scalars(sa.select(db.chats.c.id).where(db.chats.c.profile_id == uid))
        )


def test_one_chat_is_removed_from_the_database():
    client, uid = person()
    keep, gone = chat(uid), chat(uid, "delete me")
    assert client.delete(f"/api/chat/{gone}").status_code == 204
    assert stored(uid) == {keep}
    assert [c["id"] for c in client.get("/api/chat").json()] == [str(keep)]
    assert client.get(f"/api/chat/{gone}").status_code == 404
    assert client.delete(f"/api/chat/{gone}").status_code == 404


def test_deleting_all_chats_keeps_preferences():
    client, uid = person()
    chat(uid)
    chat(uid)
    client.put("/api/preferences", json={"cuisine": "Chinese"})
    assert client.delete("/api/chat").status_code == 204
    assert client.get("/api/chat").json() == []
    assert len(stored(uid)) == 1
    assert client.get("/api/preferences").json()["cuisine"] == "Chinese"
    # The preferences row is not a chat, even when its id is known.
    (saved,) = stored(uid)
    assert client.delete(f"/api/chat/{saved}").status_code == 404
    assert stored(uid) == {saved}


def test_nobody_else_can_delete_a_chat():
    owner, uid = person()
    other, _ = person()
    cid = chat(uid)
    assert other.delete(f"/api/chat/{cid}").status_code == 404
    assert other.delete("/api/chat").status_code == 204
    assert TestClient(app).delete(f"/api/chat/{cid}").status_code in {401, 403}
    owner.headers.pop("X-Twiggy")
    assert owner.delete(f"/api/chat/{cid}").status_code == 403
    assert stored(uid) == {cid}


def test_a_reply_in_progress_cannot_bring_a_chat_back():
    client, uid = person()
    cid, turns, state, lease, _ = genie.claim(uid, None)
    assert client.delete(f"/api/chat/{cid}").status_code == 204
    genie.save(uid, cid, [*turns, {"message": "late"}], state, lease)
    assert stored(uid) == set()
    assert client.delete(f"/api/chat/{uuid4()}").status_code == 404
