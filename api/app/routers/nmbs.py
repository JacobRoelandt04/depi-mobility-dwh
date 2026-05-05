"""
/nmbs-stations  — bonus: NMBS aankomsten.
"""

from __future__ import annotations

from datetime import date as Date

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import Engine
from sqlalchemy.engine import Connection

from app.core.db import call_sp, fetch_one, get_db
from app.core.errors import BadInputError, NotFoundError
from app.schemas.nmbs import NMBSArrivalsByDayResponse, NMBSStation


router = APIRouter(prefix="/nmbs-stations", tags=["nmbs-stations"])


def _ensure_station_exists(conn: Connection, key: int) -> None:
    row = fetch_one(
        conn,
        "SELECT 1 AS x FROM DimNMBSStation WHERE NMBSStationKey = :k",
        {"k": key},
    )
    if row is None:
        raise NotFoundError(
            "nmbs_station_not_found",
            f"NMBS-station '{key}' bestaat niet.",
            details={"nmbs_station_key": key},
        )


@router.get(
    "",
    response_model=list[NMBSStation],
    summary="Lijst alle NMBS-stations op (bonus)",
)
def list_stations(engine: Engine = Depends(get_db)) -> list[NMBSStation]:
    with engine.connect() as conn:
        rows = call_sp(conn, "usp_ListNMBSStations")
    return [NMBSStation(**r) for r in rows]


@router.get(
    "/{nmbs_station_key}/arrivals",
    response_model=NMBSArrivalsByDayResponse,
    summary="Aantal aankomsten op een dag (bonus)",
)
def get_arrivals_by_day(
    nmbs_station_key: int = Path(..., ge=1),
    date: Date = Query(...),
    engine: Engine = Depends(get_db),
) -> NMBSArrivalsByDayResponse:
    if date > Date.today():
        raise BadInputError(
            "date_in_future",
            "De opgegeven datum ligt in de toekomst.",
            details={"date": date.isoformat()},
        )

    with engine.connect() as conn:
        _ensure_station_exists(conn, nmbs_station_key)
        rows = call_sp(
            conn,
            "usp_GetNMBSArrivalsByDay",
            {"nmbs_station_key": nmbs_station_key, "date": date},
        )
    if not rows:
        raise NotFoundError(
            "nmbs_station_not_found",
            f"NMBS-station '{nmbs_station_key}' leverde geen resultaat.",
        )
    return NMBSArrivalsByDayResponse(**rows[0])
