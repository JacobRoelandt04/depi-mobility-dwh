"""
SQLAlchemy engine + dependencies.

Volgens de afspraak in dwh/etl/db_config.py gebruiken we een MSSQL ODBC
verbinding via pyodbc. We bouwen de connection string vanuit de Settings
en bieden:

  * `engine`        : globale SQLAlchemy Engine
  * `get_connection`: FastAPI dependency die per-request een verbinding levert
  * `call_sp`       : helper om stored procedures uit te voeren
"""

from __future__ import annotations

import logging
import urllib.parse
from contextlib import contextmanager
from typing import Any, Generator, Iterable, Mapping

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings, get_settings

log = logging.getLogger("depi.db")


def build_connection_string(settings: Settings) -> str:
    encoded_pass = urllib.parse.quote_plus(settings.db_pass)
    driver = urllib.parse.quote_plus(settings.odbc_driver)
    qs = f"driver={driver}"
    if settings.db_trust_server_certificate:
        qs += "&TrustServerCertificate=yes"
    return (
        f"mssql+pyodbc://{settings.db_user}:{encoded_pass}"
        f"@{settings.db_host}:{settings.db_port}/{settings.db_name}?{qs}"
    )


_engine: Engine | None = None


def get_engine() -> Engine:
    """Lazy singleton zodat tests de engine kunnen overriden."""
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_engine(
            build_connection_string(settings),
            pool_size=settings.db_pool_size,
            pool_recycle=settings.db_pool_recycle_seconds,
            pool_pre_ping=True,
            future=True,
        )
        log.info(
            "DB engine aangemaakt voor %s/%s via '%s'",
            settings.db_host,
            settings.db_name,
            settings.odbc_driver,
        )
    return _engine


def reset_engine() -> None:
    """Voor tests / SIGHUP-achtige reload."""
    global _engine
    if _engine is not None:
        _engine.dispose()
        _engine = None


@contextmanager
def connection_scope() -> Generator[Connection, None, None]:
    eng = get_engine()
    with eng.connect() as conn:
        try:
            yield conn
        except SQLAlchemyError:
            raise


def get_db() -> Engine:
    """FastAPI Depends-target — geeft de engine terug zonder te connecten.

    Routers openen pas een connectie *na* request-validatie via
    ``with engine.connect() as conn:``. Zo geven validatie-fouten 422
    in plaats van 503 wanneer de DB onbereikbaar is.
    """
    return get_engine()


# Backwards-compat alias (sommige tests/scripts mogen `get_connection` blijven importeren)
get_connection = get_db


def call_sp(
    conn: Connection,
    sp_name: str,
    params: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Roep een stored procedure aan met named parameters.

    Returns een lijst van rijen als gewone dicts (niet RowMapping) zodat
    de routers het zonder verdere conversie aan Pydantic kunnen doorgeven.
    """
    params = dict(params or {})
    if params:
        bind = ", ".join(f"@{k} = :{k}" for k in params)
        sql = text(f"EXEC {sp_name} {bind}")
    else:
        sql = text(f"EXEC {sp_name}")

    log.debug("SP %s params=%s", sp_name, params)
    result = conn.execute(sql, params)
    rows = [dict(row._mapping) for row in result]
    return rows


def fetch_one(
    conn: Connection,
    sql: str,
    params: Mapping[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Korte helper voor inline existence-checks (geen SP nodig)."""
    row = conn.execute(text(sql), dict(params or {})).first()
    return dict(row._mapping) if row else None


def fetch_all(
    conn: Connection,
    sql: str,
    params: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    rows = conn.execute(text(sql), dict(params or {})).all()
    return [dict(r._mapping) for r in rows]
