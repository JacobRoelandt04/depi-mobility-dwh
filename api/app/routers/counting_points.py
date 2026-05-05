"""
/counting-points  — fietstelpalen.
"""

from __future__ import annotations

from datetime import date as Date

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import Engine
from sqlalchemy.engine import Connection

from app.core.db import call_sp, fetch_one, get_db
from app.core.errors import BadInputError, NotFoundError
from app.schemas.common import Period
from app.schemas.counting_points import (
    CountingPoint,
    CountsByDateResponse,
    CountsByPeriodResponse,
    CountsRangeResponse,
    CountsRangeRow,
)


router = APIRouter(prefix="/counting-points", tags=["counting-points"])


def _ensure_counting_point_exists(conn: Connection, counting_point_id: str) -> None:
    row = fetch_one(
        conn,
        "SELECT 1 AS x FROM DimCountingPoint WHERE counting_point_id = :cp",
        {"cp": counting_point_id},
    )
    if row is None:
        raise NotFoundError(
            "counting_point_not_found",
            f"Telpaal '{counting_point_id}' bestaat niet.",
            details={"counting_point_id": counting_point_id},
        )


def _ensure_date_not_future(d: Date, field: str = "date") -> None:
    if d > Date.today():
        raise BadInputError(
            "date_in_future",
            "De opgegeven datum ligt in de toekomst.",
            details={field: d.isoformat()},
        )


@router.get(
    "",
    response_model=list[CountingPoint],
    summary="Lijst alle telpalen op",
)
def list_counting_points(engine: Engine = Depends(get_db)) -> list[CountingPoint]:
    with engine.connect() as conn:
        rows = call_sp(conn, "usp_ListCountingPoints")
    return [CountingPoint(**r) for r in rows]


@router.get(
    "/{counting_point_id}/counts",
    response_model=CountsByPeriodResponse | CountsByDateResponse,
    summary="Tellingen voor een telpaal",
    description=(
        "Twee modi (één van beide query parameters is verplicht):\n\n"
        "* `period=day|week|month|year` → totaal sinds begin van periode tot nu.\n"
        "* `date=YYYY-MM-DD` → totaal voor één specifieke dag in het verleden."
    ),
    responses={
        404: {"description": "Telpaal niet gevonden."},
        422: {"description": "Ongeldige invoer (bv. datum in toekomst, of beide/geen parameter)."},
    },
)
def get_counts(
    counting_point_id: str = Path(..., description="Natuurlijke ID van de telpaal."),
    period: Period | None = Query(default=None, description="Periode sinds begin van."),
    date:   Date   | None = Query(default=None, description="Specifieke dag in verleden."),
    engine: Engine = Depends(get_db),
):
    if (period is None) == (date is None):  # XOR check
        raise BadInputError(
            "invalid_query_combination",
            "Geef exact één van 'period' of 'date' op.",
            details={"period": period, "date": date.isoformat() if date else None},
        )
    if date is not None:
        _ensure_date_not_future(date, "date")

    with engine.connect() as conn:
        _ensure_counting_point_exists(conn, counting_point_id)

        if period is not None:
            rows = call_sp(
                conn,
                "usp_GetCountsByPeriod",
                {"counting_point_id": counting_point_id, "period": period.value},
            )
            if not rows:
                raise NotFoundError(
                    "counting_point_not_found",
                    f"Telpaal '{counting_point_id}' leverde geen resultaat.",
                )
            return CountsByPeriodResponse(**rows[0])

        # date-modus
        assert date is not None
        rows = call_sp(
            conn,
            "usp_GetCountsByDate",
            {"counting_point_id": counting_point_id, "date": date},
        )
        if not rows:
            raise NotFoundError(
                "counting_point_not_found",
                f"Telpaal '{counting_point_id}' leverde geen resultaat.",
            )
        return CountsByDateResponse(**rows[0])


@router.get(
    "/{counting_point_id}/counts/range",
    response_model=CountsRangeResponse,
    summary="Tellingen voor een datumrange (bonus)",
)
def get_counts_range(
    counting_point_id: str = Path(...),
    from_date: Date = Query(..., description="Inclusief startdatum."),
    to_date:   Date = Query(..., description="Inclusief einddatum."),
    engine: Engine = Depends(get_db),
) -> CountsRangeResponse:
    if from_date > to_date:
        raise BadInputError(
            "invalid_date_range",
            "from_date moet <= to_date zijn.",
            details={"from_date": from_date.isoformat(), "to_date": to_date.isoformat()},
        )
    _ensure_date_not_future(to_date, "to_date")

    with engine.connect() as conn:
        _ensure_counting_point_exists(conn, counting_point_id)
        rows = call_sp(
            conn,
            "usp_GetCountsRange",
            {
                "counting_point_id": counting_point_id,
                "from_date":         from_date,
                "to_date":           to_date,
            },
        )
    return CountsRangeResponse(
        counting_point_id=counting_point_id,
        from_date=from_date,
        to_date=to_date,
        rows=[CountsRangeRow(**r) for r in rows],
    )
