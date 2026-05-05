"""Tests voor /weather-stations."""

from __future__ import annotations

import datetime as dt


def test_list_stations(client, fake_db):
    fake_db.sp_returns["usp_ListWeatherStations"] = [
        {
            "weather_station_id": "GENT",
            "weather_station_name": "Gent",
            "latitude": 51.05,
            "longitude": 3.72,
            "altitude": 7.0,
            "municipality": "Gent",
            "province": "Oost-Vlaanderen",
        }
    ]
    r = client.get("/weather-stations")
    assert r.status_code == 200
    assert r.json()[0]["weather_station_id"] == "GENT"


def test_weather_by_day_ok(client, fake_db):
    fake_db.fetch_returns.append({"x": 1})
    fake_db.sp_returns["usp_GetWeatherByDay"] = [
        {
            "weather_station_id": "GENT",
            "weather_station_name": "Gent",
            "date": dt.date(2026, 4, 15),
            "wind_speed_avg_10m": 4.2,
            "wind_gusts_speed": 11.7,
        }
    ]
    r = client.get("/weather-stations/GENT/measurements", params={"date": "2026-04-15"})
    assert r.status_code == 200
    body = r.json()
    assert body["wind_speed_avg_10m"] == 4.2
    assert body["wind_gusts_speed"] == 11.7


def test_weather_404_when_unknown(client, fake_db):
    fake_db.fetch_returns.append(None)
    r = client.get("/weather-stations/NOPE/measurements", params={"date": "2026-04-15"})
    assert r.status_code == 404
    assert r.json()["error"] == "weather_station_not_found"


def test_weather_422_when_date_future(client, fake_db):
    future = (dt.date.today() + dt.timedelta(days=5)).isoformat()
    r = client.get("/weather-stations/GENT/measurements", params={"date": future})
    assert r.status_code == 422
    assert r.json()["error"] == "date_in_future"


def test_weather_range_ok(client, fake_db):
    fake_db.fetch_returns.append({"x": 1})
    fake_db.sp_returns["usp_GetWeatherRange"] = [
        {
            "weather_station_id": "GENT",
            "date": dt.date(2026, 4, 15),
            "temp_avg": 12.5,
            "temp_min": 8.0,
            "temp_max": 17.0,
            "wind_speed_avg_10m": 4.2,
            "wind_gusts_speed": 11.7,
            "precip_quantity": 0.0,
            "humidity_rel_avg": 70.0,
            "pressure": 1015.0,
            "sun_duration": 5.5,
        }
    ]
    r = client.get(
        "/weather-stations/GENT/measurements/range",
        params={"from_date": "2026-04-15", "to_date": "2026-04-16"},
    )
    assert r.status_code == 200
    assert len(r.json()["rows"]) == 1
