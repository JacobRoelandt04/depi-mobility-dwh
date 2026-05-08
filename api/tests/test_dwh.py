"""Tests voor /dwh/refresh + /dwh/stats."""

from __future__ import annotations

import os
from unittest.mock import patch


def test_refresh_requires_api_key(client, fake_db):
    r = client.post("/dwh/refresh")
    assert r.status_code == 401
    assert r.json()["error"] == "missing_or_invalid_api_key"


def test_refresh_wrong_api_key(client, fake_db):
    r = client.post("/dwh/refresh", headers={"X-API-Key": "wrong"})
    assert r.status_code == 401


def test_refresh_ok(client, fake_db, tmp_path, monkeypatch):
    import types as _types
    fake_module = _types.SimpleNamespace(
        run_dwh_update=lambda: None,
        run_dwh_update_with_logs=lambda quiet=False: str(tmp_path / "fake_etl.log"),
    )
    from app.routers import dwh as dwh_router

    monkeypatch.setattr(
        dwh_router.get_settings(),
        "dwh_refresh_lock_path",
        tmp_path / "dwh.lock",
    )

    with patch.object(dwh_router, "_import_etl", return_value=fake_module):
        r = client.post("/dwh/refresh", headers={"X-API-Key": "test-key"})

    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "ok"
    assert "duration_ms" in body
    assert body["log_file"].endswith("fake_etl.log")


def test_refresh_conflict_when_locked(client, fake_db, tmp_path, monkeypatch):
    from app.routers import dwh as dwh_router

    settings = dwh_router.get_settings()
    lock_path = tmp_path / "dwh.lock"
    monkeypatch.setattr(settings, "dwh_refresh_lock_path", lock_path)

    # Pre-create lock om concurrent refresh te simuleren
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text("pid=99999")

    import types as _types
    fake_module = _types.SimpleNamespace(
        run_dwh_update=lambda: None,
        run_dwh_update_with_logs=lambda quiet=False: "/tmp/fake.log",
    )
    with patch.object(dwh_router, "_import_etl", return_value=fake_module):
        r = client.post("/dwh/refresh", headers={"X-API-Key": "test-key"})

    assert r.status_code == 409
    assert r.json()["error"] == "refresh_in_progress"


def test_dwh_stats_ok(client, fake_db):
    fake_db.sp_returns["usp_GetDwhStats"] = [
        {"table_name": "DimCountingPoint",        "row_count": 50},
        {"table_name": "FactCountings",           "row_count": 12345},
    ]
    r = client.get("/dwh/stats")
    assert r.status_code == 200
    tables = r.json()["tables"]
    assert any(t["table_name"] == "FactCountings" for t in tables)
