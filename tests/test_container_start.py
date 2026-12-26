"""Container startup preserves a persistent synthetic database."""

import sqlite3
from contextlib import closing

import pytest

from app import container_start
from app.tools.database import get_record_count


def test_initializes_synthetic_database_once(tmp_path):
    db_path = tmp_path / "storage" / "agent.db"
    container_start.ensure_database(db_path)
    assert get_record_count("tenants", db_path) > 0

    with closing(sqlite3.connect(db_path)) as connection, connection:
        connection.execute("CREATE TABLE preserved (value TEXT)")
        connection.execute("INSERT INTO preserved VALUES ('kept')")

    container_start.ensure_database(db_path)
    with closing(sqlite3.connect(db_path)) as connection:
        assert connection.execute("SELECT value FROM preserved").fetchone() == ("kept",)
    assert list(db_path.parent.glob(".pg02-init-*")) == []


def test_failed_initialization_cleans_up_and_does_not_publish(monkeypatch, tmp_path):
    db_path = tmp_path / "agent.db"

    def fail(_path):
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr(container_start, "initialize_database", fail)
    with pytest.raises(RuntimeError):
        container_start.ensure_database(db_path)
    assert not db_path.exists()
    assert list(tmp_path.iterdir()) == []


def test_start_uses_render_port(monkeypatch):
    monkeypatch.setenv("PORT", "10000")
    monkeypatch.setattr(container_start, "ensure_database", lambda: None)
    calls = []
    monkeypatch.setattr(container_start.os, "execvp", lambda *args: calls.append(args))
    container_start.main()
    assert calls == [("uvicorn", ["uvicorn", "app.api:app", "--host", "0.0.0.0", "--port", "10000"])]
