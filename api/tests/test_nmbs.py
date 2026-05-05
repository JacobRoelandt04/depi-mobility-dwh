"""Tests voor /nmbs-stations."""

from __future__ import annotations

import datetime as dt


def test_list_nmbs(client, fake_db):
    fake_db.sp_returns["usp_ListNMBSStations"] = [
        {
            "nmbs_station_key": 1,
            "station_name": "Gent-Sint-Pieters",
            "latitude": 51.04,
            "longitude": 3.71,
            "municipality": "Gent",
            "province": "Oost-Vlaanderen",
        }
    ]
    r = client.get("/nmbs-stations")
    assert r.status_code == 200
    assert r.json()[0]["station_name"] == "Gent-Sint-Pieters"


def test_nmbs_arrivals_ok(client, fake_db):
    fake_db.fetch_returns.append({"x": 1})
    fake_db.sp_returns["usp_GetNMBSArrivalsByDay"] = [
        {
            "nmbs_station_key": 1,
            "station_name": "Gent-Sint-Pieters",
            "date": dt.date(2026, 4, 15),
            "total_arrivals": 240,
            "sample_count": 240,
        }
    ]
    r = client.get("/nmbs-stations/1/arrivals", params={"date": "2026-04-15"})
    assert r.status_code == 200
    assert r.json()["total_arrivals"] == 240


def test_nmbs_404(client, fake_db):
    fake_db.fetch_returns.append(None)
    r = client.get("/nmbs-stations/9999/arrivals", params={"date": "2026-04-15"})
    assert r.status_code == 404
    assert r.json()["error"] == "nmbs_station_not_found"


def test_nmbs_422_future(client, fake_db):
    future = (dt.date.today() + dt.timedelta(days=5)).isoformat()
    r = client.get("/nmbs-stations/1/arrivals", params={"date": future})
    assert r.status_code == 422
