import os
import random
import threading
import time
from functools import cache

import sqlalchemy as sa

metadata = sa.MetaData()
restaurants = sa.Table(
    "restaurants",
    metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("city", sa.Text, nullable=False, index=True),
    sa.Column("name", sa.Text, nullable=False),
    sa.Column("cuisine", sa.Text, nullable=False),
    sa.Column("description", sa.Text, nullable=False),
    sa.Column("is_open", sa.Boolean, nullable=False),
    sa.Column("latitude", sa.Float, nullable=False),
    sa.Column("longitude", sa.Float, nullable=False),
    sa.Column("rating", sa.Float, nullable=False),
    sa.CheckConstraint("rating BETWEEN 0 AND 5"),
    sa.CheckConstraint(
        "latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180"
    ),
)
items = sa.Table(
    "menu_items",
    metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column(
        "restaurant_id", sa.ForeignKey("restaurants.id"), nullable=False, index=True
    ),
    sa.Column("name", sa.Text, nullable=False),
    sa.Column("diet", sa.Text, nullable=False),
    sa.Column("jain", sa.Boolean, nullable=False),
    sa.Column("spice", sa.Integer, nullable=False),
    sa.Column("price_inr", sa.Integer, nullable=False),
    sa.Column("prep_minutes", sa.Integer, nullable=False),
    sa.Column("rating", sa.Float, nullable=False),
    sa.Column("photo", sa.Text, nullable=False),
    sa.CheckConstraint("diet IN ('Veg','Egg','Non-veg')"),
    sa.CheckConstraint("NOT jain OR diet = 'Veg'"),
    sa.CheckConstraint("price_inr > 0 AND prep_minutes > 0"),
    sa.CheckConstraint("spice BETWEEN 0 AND 5 AND rating BETWEEN 0 AND 5"),
)
allergens = sa.Table(
    "allergens", metadata, sa.Column("name", sa.Text, primary_key=True)
)
links = sa.Table(
    "menu_item_allergens",
    metadata,
    sa.Column(
        "item_id", sa.ForeignKey("menu_items.id", ondelete="CASCADE"), primary_key=True
    ),
    sa.Column("allergen", sa.ForeignKey("allergens.name"), primary_key=True),
)


def patiently(dialect, record, args, params):
    """Wait briefly for a free connection. A full database is usually a short burst."""
    for wait in (0.1, 0.2, 0.4, 0.8, 1.5):
        try:
            return dialect.connect(*args, **params)
        except dialect.dbapi.OperationalError:
            # Spread the retries, so that waiting requests do not collide again.
            time.sleep(wait * random.uniform(0.5, 1.5))
    return dialect.connect(*args, **params)


creating = threading.Lock()


def engine():
    # The cache alone lets simultaneous first requests each build an engine. All
    # but one would be dropped with their connections still open.
    with creating:
        return create()


def release():
    """Close every connection that is not in use."""
    if create.cache_info().currsize:
        create().dispose()


@cache
def create():
    if os.getenv("TWIGGY_LOCAL_TRANSPORT") == "1":
        # Requests share these. hosting.ReleaseConnections closes them when idle.
        pool = sa.create_engine(
            os.environ["DATABASE_URL"],
            pool_size=3,
            max_overflow=0,
            connect_args={"prepare_threshold": None},
        )
        sa.event.listen(pool, "do_connect", patiently)
    else:
        pool = sa.create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
    if os.environ.get("TWIGGY_INSTALL_V1") == "1":
        from .seed import ensure_v1

        try:
            ensure_v1(pool)
        except Exception:
            pool.dispose()
            raise
    return pool


profiles = sa.Table(
    "profiles",
    metadata,
    sa.Column("id", sa.Uuid, primary_key=True),
    sa.Column("kind", sa.Text, nullable=False),
    sa.Column("auth_id", sa.Uuid, unique=True),
    sa.Column("city", sa.Text, nullable=False),
    sa.Column("address", sa.Text, nullable=False),
    sa.Column("diet", sa.Text, nullable=False),
    sa.Column("allergens", sa.ARRAY(sa.Text), nullable=False),
    sa.Column("budget", sa.Integer, nullable=False),
    sa.CheckConstraint("diet IN ('veg','jain','eggetarian','nonveg')"),
    sa.CheckConstraint("budget > 0"),
    sa.CheckConstraint(
        "kind IN ('member','demo','eval') AND (kind='member')=(auth_id IS NOT NULL)"
    ),
)

sessions = sa.Table(
    "twiggy_sessions",
    metadata,
    sa.Column("digest", sa.String(64), primary_key=True),
    sa.Column(
        "profile_id",
        sa.ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False, index=True),
)

carts = sa.Table(
    "carts",
    metadata,
    sa.Column(
        "profile_id", sa.ForeignKey("profiles.id", ondelete="CASCADE"), primary_key=True
    ),
    sa.Column("revision", sa.BigInteger, nullable=False, server_default="0"),
    sa.Column("max_total_inr", sa.Integer),
    sa.CheckConstraint("max_total_inr > 0", name="positive_cart_limit"),
)

cart_items = sa.Table(
    "cart_items",
    metadata,
    sa.Column(
        "profile_id",
        sa.ForeignKey("carts.profile_id", ondelete="CASCADE"),
        primary_key=True,
    ),
    sa.Column("item_id", sa.ForeignKey("menu_items.id"), primary_key=True),
    sa.Column("quantity", sa.Integer, nullable=False),
    sa.CheckConstraint("quantity BETWEEN 1 AND 99"),
)

previews = sa.Table(
    "order_previews",
    metadata,
    sa.Column(
        "profile_id",
        sa.ForeignKey("carts.profile_id", ondelete="CASCADE"),
        primary_key=True,
    ),
    sa.Column("token_digest", sa.String(64), nullable=False, unique=True),
    sa.Column("snapshot_digest", sa.String(64), nullable=False),
    sa.Column("step", sa.Integer, nullable=False),
    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("step BETWEEN 0 AND 2"),
)

orders = sa.Table(
    "orders",
    metadata,
    sa.Column("id", sa.Uuid, primary_key=True),
    sa.Column("profile_id", sa.ForeignKey("profiles.id"), nullable=False, index=True),
    sa.Column("cart_revision", sa.BigInteger, nullable=False),
    sa.Column("snapshot", sa.JSON, nullable=False),
    sa.Column("address", sa.Text, nullable=False),
    sa.Column("placed_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("cancelled_at", sa.DateTime(timezone=True)),
    sa.UniqueConstraint("profile_id", "cart_revision"),
)

chats = sa.Table(
    "conversations",
    metadata,
    sa.Column("id", sa.Uuid, primary_key=True),
    sa.Column(
        "profile_id",
        sa.ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("turns", sa.JSON, nullable=False),
    sa.Column("state", sa.JSON, nullable=False),
    sa.Column("busy_until", sa.DateTime(timezone=True)),
)

invites = sa.Table(
    "group_invites",
    metadata,
    sa.Column(
        "profile_id", sa.ForeignKey("profiles.id", ondelete="CASCADE"), primary_key=True
    ),
    sa.Column("digest", sa.Text, unique=True, nullable=False),
    sa.Column("expires", sa.DateTime(timezone=True), nullable=False),
)
