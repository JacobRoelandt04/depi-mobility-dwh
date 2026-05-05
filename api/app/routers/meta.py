"""
Meta endpoints — health, metrics, dwh stats.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings, get_settings
from app.core.db import call_sp, get_db, get_engine
from app.core import metrics as metrics_mod
from app.schemas.common import HealthResponse
from app.schemas.meta import DwhStatsResponse, DwhStatsRow, MetricsResponse


router = APIRouter(tags=["meta"])
log = logging.getLogger("depi.meta")


@router.get("/health", response_model=HealthResponse, summary="Liveness + DB-ping")
def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    db_ok = True
    try:
        with get_engine().connect() as c:
            c.execute(text("SELECT 1")).scalar()
    except SQLAlchemyError as e:
        log.warning("Health check faalde op DB: %s", e)
        db_ok = False

    return HealthResponse(
        status="ok" if db_ok else "degraded",
        name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        db_reachable=db_ok,
    )


@router.get(
    "/metrics",
    response_model=MetricsResponse,
    summary="Functionele metrics: count + avg/max ms per operatie",
)
def metrics() -> MetricsResponse:
    return MetricsResponse(**metrics_mod.snapshot())


@router.get(
    "/dwh/stats",
    response_model=DwhStatsResponse,
    summary="Aantal rijen per (dim/fact) tabel — bonus",
    tags=["dwh"],
)
def dwh_stats(engine: Engine = Depends(get_db)) -> DwhStatsResponse:
    with engine.connect() as conn:
        rows = call_sp(conn, "usp_GetDwhStats")
    return DwhStatsResponse(tables=[DwhStatsRow(**r) for r in rows])
