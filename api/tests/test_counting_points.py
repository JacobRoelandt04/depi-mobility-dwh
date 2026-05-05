"""Tests voor /counting-points."""

from __future__ import annotations

import datetime as dt


def _existence_yes(fake_db):
    fake_db.fetch_returns.append({"x": 1})


def _existence_no(fake_db):
    fake_db.fetch_returns.append(None)


def test_list_counting_points(client, fake_db):
    fake_db.sp_returns["usp_ListCountingPoints"] = [
        {
            "counting_point_id": "GTL2",
            "counting_point_name": "Coupure Links",
            "latitude": 51.0,
            "longitude": 3.7,
            "first_data": dt.date(2020, 1, 1),
            "granularity": "1day",
            "directional": True,
            "direction_name_in":  "Naar centrum",
            "direction_name_out": "Uit centrum",
            "municipality": "Gent",
            "province": "Oost-Vlaanderen",
        }
    ]
    r = client.get("/counting-points")
    assert r.status_code == 200
    body = r.json()
    assert isinstance(body, list)
    assert body[0]["counting_point_id"] == "GTL2"


def test_counts_by_period_ok(client, fake_db):
    _existence_yes(fake_db)
    fake_db.sp_returns["usp_GetCountsByPeriod"] = [
        {
            "counting_point_id": "GTL2",
            "counting_point_name": "Coupure Links",
            "period": "week",
            "period_start": dt.date(2026, 5, 4),
            "period_end":   dt.date(2026, 5, 5),
            "total_counts": 3421,
            "direction_in_counts": 1820,
            "direction_out_counts": 1601,
        }
    ]
    r = client.get("/counting-points/GTL2/counts", params={"period": "week"})
    assert r.status_code == 200
    body = r.json()
    assert body["total_counts"] == 3421
    assert body["period"] == "week"

    # SP kreeg juiste params
    sp_name, params = fake_db.sp_calls[-1]
    assert sp_name == "usp_GetCountsByPeriod"
    assert params == {"counting_point_id": "GTL2", "period": "week"}


def test_counts_by_date_ok(client, fake_db):
    _existence_yes(fake_db)
    fake_db.sp_returns["usp_GetCountsByDate"] = [
        {
            "counting_point_id": "GTL2",
            "counting_point_name": "Coupure Links",
            "date": dt.date(2026, 4, 15),
            "total_counts": 1234,
            "direction_in_counts": 700,
            "direction_out_counts": 534,
        }
    ]
    r = client.get("/counting-points/GTL2/counts", params={"date": "2026-04-15"})
    assert r.status_code == 200
    assert r.json()["total_counts"] == 1234


def test_counts_404_when_unknown(client, fake_db):
    _existence_no(fake_db)
    r = client.get("/counting-points/UNKNOWN/counts", params={"period": "day"})
    assert r.status_code == 404
    assert r.json()["error"] == "counting_point_not_found"


def test_counts_422_when_no_query(client, fake_db):
    r = client.get("/counting-points/GTL2/counts")
    assert r.status_code == 422
    assert r.json()["error"] == "invalid_query_combination"


def test_counts_422_when_both_query(client, fake_db):
    r = client.get("/counting-points/GTL2/counts", params={"period": "day", "date": "2026-01-01"})
    assert r.status_code == 422


def test_counts_422_when_date_in_future(client, fake_db):
    _existence_yes(fake_db)
    future = (dt.date.today() + dt.timedelta(days=5)).isoformat()
    r = client.get("/counting-points/GTL2/counts", params={"date": future})
    assert r.status_code == 422
    assert r.json()["error"] == "date_in_future"


def test_counts_422_when_invalid_period(client, fake_db):
    r = client.get("/counting-points/GTL2/counts", params={"period": "decade"})
    # Pydantic enum validation -> 422 met validation_error
    assert r.status_code == 422
    assert r.json()["error"] == "validation_error"


def test_counts_range_ok(client, fake_db):
    _existence_yes(fake_db)
    fake_db.sp_returns["usp_GetCountsRange"] = [
        {
            "counting_point_id": "GTL2",
            "date": dt.date(2026, 4, 15),
            "total_counts": 100,
            "direction_in_counts": 60,
            "direction_out_counts": 40,
        },
        {
            "counting_point_id": "GTL2",
            "date": dt.date(2026, 4, 16),
            "total_counts": 120,
            "direction_in_counts": 70,
            "direction_out_counts": 50,
        },
    ]
    r = client.get(
        "/counting-points/GTL2/counts/range",
        params={"from_date": "2026-04-15", "to_date": "2026-04-16"},
    )
    assert r.status_code == 200
    assert len(r.json()["rows"]) == 2


def test_counts_range_422_when_inverted(client, fake_db):
    r = client.get(
        "/counting-points/GTL2/counts/range",
        params={"from_date": "2026-04-16", "to_date": "2026-04-15"},
    )
    assert r.status_code == 422
    assert r.json()["error"] == "invalid_date_range"
