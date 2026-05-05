"""Tests voor /bluebike-stations."""

from __future__ import annotations

import datetime as dt


def test_list_stations(client, fake_db):
    fake_db.sp_returns["usp_ListBlueBikeStations"] = [
        {
            "bluebike_station_key": 12,
            "station_name": "Gent-Sint-Pieters",
            "address": "Koningin Maria Hendrikaplein",
            "latitude": 51.04,
            "longitude": 3.71,
            "capacity": 80,
            "min_rate": 1.0,
            "min_rate_ebike": 2.0,
            "municipality": "Gent",
            "province": "Oost-Vlaanderen",
        }
    ]
    r = client.get("/bluebike-stations")
    assert r.status_code == 200
    body = r.json()
    assert body[0]["bluebike_station_key"] == 12


def test_extremes_ok(client, fake_db):
    now = dt.datetime(2026, 5, 5, 12, 0, 0)
    start = now - dt.timedelta(days=7)
    fake_db.sp_returns["usp_GetBlueBikeExtremes7Days"] = [
        {
            "bluebike_station_key": 12,
            "station_name": "Gent-Sint-Pieters",
            "station_address": "Koningin Maria Hendrikaplein",
            "capacity": 80,
            "window_start": start,
            "window_end": now,
            "min_available_bikes": 3,
            "max_available_bikes": 72,
            "min_available_ebikes": 0,
            "max_available_ebikes": 12,
            "sample_count": 10080,
        }
    ]
    r = client.get("/bluebike-stations/availability/extremes")
    assert r.status_code == 200
    body = r.json()
    assert body["days"] == 7
    assert body["stations"][0]["min_available_bikes"] == 3
    assert body["stations"][0]["max_available_bikes"] == 72


def test_extremes_empty_db(client, fake_db):
    fake_db.sp_returns["usp_GetBlueBikeExtremes7Days"] = []
    r = client.get("/bluebike-stations/availability/extremes")
    assert r.status_code == 200
    assert r.json()["stations"] == []
