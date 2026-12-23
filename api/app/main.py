"""
Application factory voor de DEPI Web API.

Run lokaal:
    uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

Run in Docker:  zie ../Dockerfile
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core import metrics as metrics_mod
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.routers import bluebike, co2_stations, counting_points, dwh, meta, nmbs, weather


log = logging.getLogger("depi.main")


@asynccontextmanager
async def _lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings)
    log.info("DEPI API start (env=%s, version=%s)", settings.environment, settings.app_version)
    metrics_mod.start_flush_task()
    try:
        yield
    finally:
        await metrics_mod.stop_flush_task()
        log.info("DEPI API stop")


def create_app() -> FastAPI:
    settings = get_settings()

    description = (
        "REST API voor het Data Engineering Project I — DEPI 2025-2026.\n\n"
        "Ontsluit de data uit het MS SQL DWH (fietstellingen, weer, Blue Bike, "
        "NMBS) via stored procedures. Beveiligde endpoints vereisen een "
        f"`{settings.api_key_header}` header.\n\n"
        "Voor interactieve documentatie: zie /docs (Swagger) of /redoc."
    )

    app = FastAPI(
        title=settings.app_name,
        description=description,
        version=settings.app_version,
        docs_url=settings.docs_url,
        redoc_url=settings.redoc_url,
        openapi_url=settings.openapi_url,
        contact={
            "name": "Jacob Roelandt, lid1, lid2",
            "url":  "https://github.com/JacobRoelandt04/depi-mobility-dwh",
        },
        license_info={"name": "Educational use", "url": "https://example.com/"},
        openapi_tags=[
            {"name": "counting-points",   "description": "Fietstelpalen — Stad Gent."},
            {"name": "weather-stations",  "description": "Weerstations & meteo data."},
            {"name": "bluebike-stations", "description": "Blue Bike beschikbaarheid."},
            {"name": "nmbs-stations",     "description": "NMBS-aankomsten (bonus)."},
            {"name": "co2-stations",      "description": "Luchtkwaliteit / CO2 metingen."},
            {"name": "dwh",               "description": "Data Warehouse beheer."},
            {"name": "meta",              "description": "Health, metrics."},
        ],
        lifespan=_lifespan,
    )

    # CORS: ruim, want het is alleen een API zonder front-end auth (cookies).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Metrics middleware moet *na* CORS zodat het de echte response status
    # ziet incl. preflight responses.
    app.add_middleware(metrics_mod.MetricsMiddleware)

    register_exception_handlers(app)

    # Routers
    app.include_router(meta.router)
    app.include_router(counting_points.router)
    app.include_router(weather.router)
    app.include_router(bluebike.router)
    app.include_router(nmbs.router)
    app.include_router(co2_stations.router)
    app.include_router(dwh.router)

    return app


app = create_app()
