"""Serverless copies share a few database connections and must give them back."""

from concurrent.futures import ThreadPoolExecutor

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from app import db
from app.main import app

PROFILE = {"city": "Pune", "diet": "nonveg", "allergens": []}


@pytest.fixture
def serverless(monkeypatch):
    monkeypatch.setenv("TWIGGY_LOCAL_TRANSPORT", "1")
    db.create.cache_clear()
    yield db.engine()
    db.engine().dispose()
    db.create.cache_clear()


def test_simultaneous_first_requests_share_one_engine(serverless):
    db.create.cache_clear()
    with ThreadPoolExecutor(8) as threads:
        engines = list(threads.map(lambda _: db.engine(), range(8)))
    assert len({id(e) for e in engines}) == 1


@pytest.fixture
def opened(serverless):
    count = []
    sa.event.listen(serverless, "connect", lambda *args: count.append(1))
    return count


def test_one_request_reuses_a_connection_and_returns_it(serverless, opened):
    client = TestClient(app, headers={"X-Twiggy": "web"})
    token = client.post("/api/eval/token", json=PROFILE).json()["token"]
    del opened[:]
    # Signing in and reading the cart are separate transactions.
    cart = client.get("/api/cart", headers={"Authorization": f"Bearer {token}"})
    assert cart.status_code == 200
    assert len(opened) == 1
    assert serverless.pool.checkedin() == serverless.pool.checkedout() == 0


def test_a_failed_request_returns_its_connection(serverless, opened):
    client = TestClient(app)
    assert client.get("/api/restaurants/nope/menu").status_code == 404
    assert len(opened) == 1
    assert serverless.pool.checkedin() == serverless.pool.checkedout() == 0


def test_a_full_database_is_retried(serverless, monkeypatch):
    dialect = serverless.dialect
    real, refused = dialect.connect, []

    def busy(*args, **params):
        if len(refused) < 2:
            refused.append(1)
            raise dialect.dbapi.OperationalError("max clients reached")
        return real(*args, **params)

    monkeypatch.setattr(dialect, "connect", busy)
    monkeypatch.setattr(db.time, "sleep", lambda seconds: None)
    with serverless.connect() as conn:
        assert conn.scalar(sa.text("SELECT 1")) == 1
    assert len(refused) == 2
