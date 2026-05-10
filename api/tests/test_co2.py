"""Tests voor /co2-stations."""

from __future__ import annotations

import datetime as dt
import json


def test_list_co2_stations(client, fake_db):
    fake_db.sp_returns["usp_ListCo2Stations"] = [
        {
            "station_id": 3126,
            "station_name": "43N070 - MONS",
            "is_mobile": False,
            "is_monitor": True,
            "owner_name": "Unknown Governmental Organization",
            "provider_name": "EEA",
            "last_seen": dt.datetime(2026, 5, 7, 20, 45),
            "is_active": True,
            "municipality": "Mons",
            "province": "Hainaut",
        }
    ]
    r = client.get("/co2-stations")
    assert r.status_code == 200
    assert r.json()[0]["station_id"] == 3126


def test_co2_station_detail_parses_sensors(client, fake_db):
    sensors_json = json.dumps([
        {"id": 12446, "name": "o3 µg/m³", "parameter": {
            "id": 3, "name": "o3", "units": "µg/m³", "displayName": "O₃ mass"}},
        {"id": 9924,  "name": "no2 µg/m³", "parameter": {
            "id": 5, "name": "no2", "units": "µg/m³", "displayName": "NO₂ mass"}},
    ])
    fake_db.sp_returns["usp_GetCo2StationDetail"] = [
        {
            "station_id": 3126,
            "station_name": "43N070 - MONS",
            "is_mobile": False,
            "is_monitor": True,
            "owner_name": "X",
            "provider_name": "EEA",
            "last_seen": dt.datetime(2026, 5, 7, 20, 45),
            "is_active": True,
            "sensors_json": sensors_json,
            "municipality": "Mons",
            "province": "Hainaut",
        }
    ]
    r = client.get("/co2-stations/3126")
    assert r.status_code == 200
    body = r.json()
    assert body["station_id"] == 3126
    sensors = body["sensors"]
    assert len(sensors) == 2
    assert sensors[0]["sensor_id"] == 12446
    assert sensors[0]["parameter_name"] == "o3"
    assert sensors[0]["parameter_units"] == "µg/m³"


def test_co2_station_detail_404(client, fake_db):
    fake_db.sp_returns["usp_GetCo2StationDetail"] = []
    r = client.get("/co2-stations/9999999")
    assert r.status_code == 404
    assert r.json()["error"] == "co2_station_not_found"


def test_co2_measurements_ok(client, fake_db):
    fake_db.fetch_returns.append({"x": 1})
    fake_db.sp_returns["usp_GetCo2MeasurementsByDay"] = [
        {
            "sensor_id": 12446,
            "parameter_name": "o3",
            "parameter_units": "µg/m³",
            "parameter_display_name": "O₃ mass",
            "avg_value": 27.0,
            "min_value": 20.5,
            "max_value": 33.5,
            "total_observations": 24,
        }
    ]
    r = client.get("/co2-stations/3126/measurements", params={"date": "2026-01-01"})
    assert r.status_code == 200
    body = r.json()
    assert body["station_id"] == 3126
    assert body["measurements"][0]["parameter_name"] == "o3"
    assert body["measurements"][0]["avg_value"] == 27.0


def test_co2_measurements_404(client, fake_db):
    fake_db.fetch_returns.append(None)
    r = client.get("/co2-stations/9999/measurements", params={"date": "2026-01-01"})
    assert r.status_code == 404
    assert r.json()["error"] == "co2_station_not_found"


def test_co2_measurements_422_future(client, fake_db):
    future = (dt.date.today() + dt.timedelta(days=5)).isoformat()
    r = client.get("/co2-stations/3126/measurements", params={"date": future})
    assert r.status_code == 422
    assert r.json()["error"] == "date_in_future"


def test_co2_measurements_422_invalid_id(client, fake_db):
    r = client.get("/co2-stations/0/measurements", params={"date": "2026-01-01"})
    assert r.status_code == 422
