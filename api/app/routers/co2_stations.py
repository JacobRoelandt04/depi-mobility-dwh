"""
/co2-stations  — air-quality / CO2 meetstations.
"""

from __future__ import annotations

import json
import logging
from datetime import date as Date

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import Engine

from app.core.db import call_sp, fetch_one, get_db
from app.core.errors import BadInputError, NotFoundError
from app.schemas.co2 import (
    Co2MeasurementRow,
    Co2MeasurementsByDayResponse,
    Co2Sensor,
    Co2Station,
    Co2StationDetail,
)


router = APIRouter(prefix="/co2-stations", tags=["co2-stations"])
log = logging.getLogger("depi.co2")


def _ensure_station_exists(conn, station_id: int) -> None:
    row = fetch_one(
        conn,
        "SELECT 1 AS x FROM DimCo2Stations WHERE station_id = :s",
        {"s": station_id},
    )
    if row is None:
        raise NotFoundError(
            "co2_station_not_found",
            f"CO2-station '{station_id}' bestaat niet.",
            details={"station_id": station_id},
        )


def _parse_sensors(raw: str | None) -> list[Co2Sensor]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        log.warning("Kon sensors-JSON niet parsen: %r", raw[:200] if raw else None)
        return []

    sensors: list[Co2Sensor] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        param = item.get("parameter") or {}
        sensors.append(Co2Sensor(
            sensor_id=int(item.get("id")),
            parameter_name=param.get("name"),
            parameter_units=param.get("units"),
            parameter_display_name=param.get("displayName"),
        ))
    return sensors


@router.get(
    "",
    response_model=list[Co2Station],
    summary="Lijst alle CO2 / luchtkwaliteit-stations op",
)
def list_stations(engine: Engine = Depends(get_db)) -> list[Co2Station]:
    with engine.connect() as conn:
        rows = call_sp(conn, "usp_ListCo2Stations")
    return [Co2Station(**r) for r in rows]


@router.get(
    "/{station_id}",
    response_model=Co2StationDetail,
    summary="Details van één station incl. sensoren",
)
def get_station_detail(
    station_id: int = Path(..., ge=1),
    engine: Engine = Depends(get_db),
) -> Co2StationDetail:
    with engine.connect() as conn:
        rows = call_sp(
            conn,
            "usp_GetCo2StationDetail",
            {"station_id": station_id},
        )
    if not rows:
        raise NotFoundError(
            "co2_station_not_found",
            f"CO2-station '{station_id}' bestaat niet.",
            details={"station_id": station_id},
        )
    row = dict(rows[0])
    sensors = _parse_sensors(row.pop("sensors_json", None))
    return Co2StationDetail(**row, sensors=sensors)


@router.get(
    "/{station_id}/measurements",
    response_model=Co2MeasurementsByDayResponse,
    summary="Aggregaten per sensor voor een station op een dag",
    responses={
        404: {"description": "Station niet gevonden."},
        422: {"description": "Datum in toekomst of ongeldige invoer."},
    },
)
def get_measurements_by_day(
    station_id: int = Path(..., ge=1),
    date: Date = Query(..., description="Dag waarvoor we metingen willen."),
    engine: Engine = Depends(get_db),
) -> Co2MeasurementsByDayResponse:
    if date > Date.today():
        raise BadInputError(
            "date_in_future",
            "De opgegeven datum ligt in de toekomst.",
            details={"date": date.isoformat()},
        )

    with engine.connect() as conn:
        _ensure_station_exists(conn, station_id)
        rows = call_sp(
            conn,
            "usp_GetCo2MeasurementsByDay",
            {"station_id": station_id, "date": date},
        )

    return Co2MeasurementsByDayResponse(
        station_id=station_id,
        date=date,
        measurements=[Co2MeasurementRow(**r) for r in rows],
    )
