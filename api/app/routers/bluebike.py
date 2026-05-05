"""
/bluebike-stations  — beschikbaarheid van Blue Bike fietsen.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import Engine

from app.core.db import call_sp, get_db
from app.schemas.bluebike import (
    BlueBikeExtremesResponse,
    BlueBikeExtremesRow,
    BlueBikeStation,
)


router = APIRouter(prefix="/bluebike-stations", tags=["bluebike-stations"])


@router.get(
    "",
    response_model=list[BlueBikeStation],
    summary="Lijst alle Blue Bike-locaties op",
)
def list_stations(engine: Engine = Depends(get_db)) -> list[BlueBikeStation]:
    with engine.connect() as conn:
        rows = call_sp(conn, "usp_ListBlueBikeStations")
    return [BlueBikeStation(**r) for r in rows]


@router.get(
    "/availability/extremes",
    response_model=BlueBikeExtremesResponse,
    summary="Hoogste/laagste beschikbaarheid per station — afgelopen 7 dagen",
    description=(
        "Voor elke Blue Bike-locatie het minimum en maximum aantal beschikbare "
        "fietsen tijdens een rolling window van 7 dagen tegenover het huidige "
        "tijdstip. Geen invoer vereist."
    ),
)
def get_extremes(
    engine: Engine = Depends(get_db),
) -> BlueBikeExtremesResponse:
    with engine.connect() as conn:
        rows = call_sp(conn, "usp_GetBlueBikeExtremes7Days")

    if not rows:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        return BlueBikeExtremesResponse(
            days=7,
            window_start=now - timedelta(days=7),
            window_end=now,
            stations=[],
        )

    return BlueBikeExtremesResponse(
        days=7,
        window_start=rows[0]["window_start"],
        window_end=rows[0]["window_end"],
        stations=[BlueBikeExtremesRow(**r) for r in rows],
    )
