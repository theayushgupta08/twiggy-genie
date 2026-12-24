"""Serverless copies share a few database connections and must give them back."""

import pytest
import sqlalchemy as sa

from app import db


@pytest.fixture
def serverless(monkeypatch):
    monkeypatch.setenv("TWIGGY_LOCAL_TRANSPORT", "1")
    db.engine.cache_clear()
    yield db.engine()
    db.engine.cache_clear()


def test_no_connection_is_kept_after_use(serverless):
    with serverless.connect() as conn:
        pid = conn.scalar(sa.text("SELECT pg_backend_pid()"))
    with serverless.connect() as conn:
        assert conn.scalar(sa.text("SELECT pg_backend_pid()")) != pid
    assert isinstance(serverless.pool, sa.NullPool)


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
