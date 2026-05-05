"""Tests voor /health en /metrics."""

from __future__ import annotations


def test_health_ok(client, fake_db):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["db_reachable"] is True


def test_metrics_records_calls(client, fake_db):
    fake_db.sp_returns["usp_ListCountingPoints"] = []

    # Zonder requests is operations leeg
    r = client.get("/metrics")
    initial_ops = {o["operation"] for o in r.json()["operations"]}

    client.get("/counting-points")
    client.get("/counting-points")

    r = client.get("/metrics")
    body = r.json()
    ops = {o["operation"]: o for o in body["operations"]}

    # Onze nieuwe operatie zit erin
    assert "GET /counting-points" in ops
    assert ops["GET /counting-points"]["count"] == 2
    assert ops["GET /counting-points"]["max_ms"] >= 0
