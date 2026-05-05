"""
/weather-stations  — meteo dimensies + factuurvragen per dag.
"""

from __future__ import annotations

from datetime import date as Date

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import Engine
from sqlalchemy.engine import Connection

from app.core.db import call_sp, fetch_one, get_db
from app.core.errors import BadInputError, NotFoundError
from app.schemas.weather import (
    WeatherDayResponse,
    WeatherRangeResponse,
    WeatherRangeRow,
    WeatherStation,
)


router = APIRouter(prefix="/weather-stations", tags=["weather-stations"])


def _ensure_station_exists(conn: Connection, station_id: str) -> None:
    row = fetch_one(
        conn,
        "SELECT 1 AS x FROM DimWeatherStation WHERE WeatherStationID = :ws",
        {"ws": station_id},
    )
    if row is None:
        raise NotFoundError(
            "weather_station_not_found",
            f"Weerstation '{station_id}' bestaat niet.",
            details={"weather_station_id": station_id},
        )


def _ensure_date_not_future(d: Date, field: str) -> None:
    if d > Date.today():
        raise BadInputError(
            "date_in_future",
            "De opgegeven datum ligt in de toekomst.",
            details={field: d.isoformat()},
        )


@router.get(
    "",
    response_model=list[WeatherStation],
    summary="Lijst alle weerstations op",
)
def list_stations(engine: Engine = Depends(get_db)) -> list[WeatherStation]:
    with engine.connect() as conn:
        rows = call_sp(conn, "usp_ListWeatherStations")
    return [WeatherStation(**r) for r in rows]


@router.get(
    "/{weather_station_id}/measurements",
    response_model=WeatherDayResponse,
    summary="Wind op een specifieke dag (avg 10m + max windvlaag)",
    responses={
        404: {"description": "Weerstation niet gevonden."},
        422: {"description": "Datum in toekomst of ongeldige invoer."},
    },
)
def get_weather_by_day(
    weather_station_id: str = Path(...),
    date: Date = Query(..., description="Dag waarvoor we metingen willen."),
    engine: Engine = Depends(get_db),
) -> WeatherDayResponse:
    _ensure_date_not_future(date, "date")

    with engine.connect() as conn:
        _ensure_station_exists(conn, weather_station_id)
        rows = call_sp(
            conn,
            "usp_GetWeatherByDay",
            {"weather_station_id": weather_station_id, "date": date},
        )
    if not rows:
        raise NotFoundError(
            "weather_station_not_found",
            f"Weerstation '{weather_station_id}' leverde geen resultaat.",
        )
    return WeatherDayResponse(**rows[0])


@router.get(
    "/{weather_station_id}/measurements/range",
    response_model=WeatherRangeResponse,
    summary="Meerdere dagen meteo data (bonus)",
)
def get_weather_range(
    weather_station_id: str = Path(...),
    from_date: Date = Query(...),
    to_date:   Date = Query(...),
    engine: Engine = Depends(get_db),
) -> WeatherRangeResponse:
    if from_date > to_date:
        raise BadInputError(
            "invalid_date_range",
            "from_date moet <= to_date zijn.",
            details={"from_date": from_date.isoformat(), "to_date": to_date.isoformat()},
        )
    _ensure_date_not_future(to_date, "to_date")

    with engine.connect() as conn:
        _ensure_station_exists(conn, weather_station_id)
        rows = call_sp(
            conn,
            "usp_GetWeatherRange",
            {
                "weather_station_id": weather_station_id,
                "from_date":          from_date,
                "to_date":            to_date,
            },
        )
    return WeatherRangeResponse(
        weather_station_id=weather_station_id,
        from_date=from_date,
        to_date=to_date,
        rows=[WeatherRangeRow(**r) for r in rows],
    )
