"""Run manually with a trusted DB connection. Dry run unless explicitly applied."""

import argparse
from datetime import timedelta
import sqlalchemy as sa
from . import db


def cleanup(conn, apply):
    counts = {}
    now = sa.func.now()
    old = now - timedelta(days=7)
    sessions = db.sessions
    # Keep 7 days of expired identities to distinguish abandoned demo users
    # from members and preserve a window for debugging.
    expired = (
        sa.select(sessions.c.profile_id)
        .group_by(sessions.c.profile_id)
        .having(sa.func.max(sessions.c.expires_at) < old)
    )
    candidates = sa.select(db.profiles.c.id).where(
        db.profiles.c.kind.in_(("demo", "eval")),
        db.profiles.c.id.in_(expired),
        ~sa.exists().where(db.orders.c.profile_id == db.profiles.c.id),
    )
    for table, condition in (
        (db.previews, db.previews.c.expires_at < now),
        (db.invites, db.invites.c.expires < now),
        (db.profiles, db.profiles.c.id.in_(candidates)),
        (sessions, sessions.c.expires_at < old),
    ):
        counts[table.name] = conn.scalar(
            sa.select(sa.func.count()).select_from(table).where(condition)
        )
        if apply:
            conn.execute(table.delete().where(condition))
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    with db.engine().begin() as conn:
        print("Applied" if args.apply else "Dry run", cleanup(conn, args.apply))
