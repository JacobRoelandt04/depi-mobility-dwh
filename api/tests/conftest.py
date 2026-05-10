"""
Test fixtures.

We mocken de DB-laag volledig — `app.core.db.call_sp` en `fetch_one` worden
vervangen door fakes met instelbare returnwaarden. Zo zijn de tests
hermetisch en draaien ze zonder ODBC of SQL Server.
"""

from __future__ import annotations

import importlib
import os
import types
from typing import Any
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient


# Forceer test-friendly settings *voor* `app.main` import
os.environ.setdefault("API_KEY", "test-key")
os.environ.setdefault("DB_USER", "sa")
os.environ.setdefault("DB_PASS", "")
os.environ.setdefault("DB_HOST", "127.0.0.1")
os.environ.setdefault("DB_NAME", "DWH_TEST")
os.environ.setdefault("ENVIRONMENT", "test")


_ROUTER_MODULES = [
    "app.routers.counting_points",
    "app.routers.weather",
    "app.routers.bluebike",
    "app.routers.nmbs",
    "app.routers.co2_stations",
    "app.routers.meta",
]


@pytest.fixture
def fake_db(monkeypatch: pytest.MonkeyPatch):
    """
    Levert een handle waar je per SP-naam een returnwaarde kan instellen,
    en een queue van fetch_one-resultaten kan zetten.
    """

    state = types.SimpleNamespace(
        sp_calls=[],            # list[(sp_name, params)]
        sp_returns={},          # sp_name -> list[dict]
        fetch_returns=[],       # FIFO list[dict | None]
    )

    def fake_call_sp(conn, name: str, params: dict[str, Any] | None = None):
        state.sp_calls.append((name, dict(params or {})))
        rv = state.sp_returns.get(name, [])
        return [dict(r) for r in rv]  # defensieve copy

    def fake_fetch_one(conn, sql: str, params: dict[str, Any] | None = None):
        if state.fetch_returns:
            v = state.fetch_returns.pop(0)
            return None if v is None else dict(v)
        return None

    # Patch in elke router-module (waar de namen direct geïmporteerd zijn)
    for mod_name in _ROUTER_MODULES:
        mod = importlib.import_module(mod_name)
        if hasattr(mod, "call_sp"):
            monkeypatch.setattr(mod, "call_sp", fake_call_sp, raising=False)
        if hasattr(mod, "fetch_one"):
            monkeypatch.setattr(mod, "fetch_one", fake_fetch_one, raising=False)

    return state


@pytest.fixture
def client(fake_db, monkeypatch: pytest.MonkeyPatch):
    from app import main as app_main
    from app.core import db as db_mod
    from app.core import metrics as metrics_mod

    metrics_mod.reset()

    # Vervang de engine door een mock die op `.connect()` een context manager
    # met een MagicMock connection levert.
    fake_engine = MagicMock()
    fake_conn = MagicMock()
    fake_engine.connect.return_value.__enter__.return_value = fake_conn
    fake_engine.connect.return_value.__exit__.return_value = False
    # /health doet zelf een SELECT 1 op de engine
    fake_engine.connect.return_value.__enter__.return_value.execute.return_value.scalar.return_value = 1

    monkeypatch.setattr(db_mod, "get_engine", lambda: fake_engine)
    from app.routers import meta as meta_router
    monkeypatch.setattr(meta_router, "get_engine", lambda: fake_engine, raising=False)

    # Override get_db zodat routers de fake engine krijgen
    app_main.app.dependency_overrides[db_mod.get_db] = lambda: fake_engine

    with TestClient(app_main.app) as c:
        yield c

    app_main.app.dependency_overrides.clear()
