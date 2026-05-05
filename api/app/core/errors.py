"""
Centrale fouthandling.

Doel: élke foutrespons heeft dezelfde JSON-vorm:

    {
        "error":   "<machine_code>",
        "message": "<menselijke uitleg in NL>",
        "details": { ... }            # optioneel
    }

We mappen drie gevallen:

  * `ApiError`           — eigen domeinfouten (4xx)
  * `RequestValidationError` (FastAPI) — 422 input fouten van Pydantic
  * `Exception`          — vangnet voor onverwachte 500's
"""

from __future__ import annotations

import logging
import traceback
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("depi.errors")


class ApiError(Exception):
    """Domeinfout met expliciete machine code + http status."""

    def __init__(
        self,
        error: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.error = error
        self.message = message
        self.status_code = status_code
        self.details = details or {}


# Veelgebruikte specialisaties — leesbaarder dan inline ApiError-constructors
class NotFoundError(ApiError):
    def __init__(self, error: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(error, message, status.HTTP_404_NOT_FOUND, details)


class BadInputError(ApiError):
    def __init__(self, error: str, message: str, details: dict[str, Any] | None = None):
        # 422 — Unprocessable Content. Direct int gebruikt om naam-deprecaties
        # tussen Starlette versies te omzeilen.
        super().__init__(error, message, 422, details)


class ConflictError(ApiError):
    def __init__(self, error: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(error, message, status.HTTP_409_CONFLICT, details)


def _envelope(error: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {"error": error, "message": message}
    if details:
        body["details"] = details
    return body


# ---------- handlers ----------


async def _api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    log.info("ApiError %s on %s: %s", exc.error, request.url.path, exc.message)
    return JSONResponse(
        status_code=exc.status_code,
        content=_envelope(exc.error, exc.message, exc.details),
    )


async def _validation_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    # Plat de errors uit voor leesbare details
    issues = []
    for err in exc.errors():
        issues.append(
            {
                "loc":  list(err.get("loc", [])),
                "type": err.get("type"),
                "msg":  err.get("msg"),
            }
        )
    return JSONResponse(
        status_code=422,
        content=_envelope(
            "validation_error",
            "Eén of meerdere parameters zijn ongeldig.",
            {"issues": issues},
        ),
    )


async def _http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    # FastAPI's HTTPException kan reeds onze envelope dragen via detail=dict
    if isinstance(exc.detail, dict) and "error" in exc.detail:
        body = exc.detail
    else:
        body = _envelope(
            error=f"http_{exc.status_code}",
            message=str(exc.detail) if exc.detail else "HTTP fout.",
        )
    return JSONResponse(status_code=exc.status_code, content=body, headers=exc.headers)


async def _sqlalchemy_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    log.error("Database fout op %s: %s", request.url.path, exc, exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content=_envelope(
            "database_unavailable",
            "Databank is niet bereikbaar of leverde een fout.",
            {"hint": "Controleer de verbinding met SQL Server."},
        ),
    )


async def _unexpected_handler(request: Request, exc: Exception) -> JSONResponse:
    log.error("Onverwachte fout op %s: %s", request.url.path, exc)
    log.error(traceback.format_exc())
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=_envelope(
            "internal_server_error",
            "Er ging iets fout aan de serverkant.",
        ),
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _api_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_handler)
    app.add_exception_handler(StarletteHTTPException, _http_exception_handler)
    app.add_exception_handler(SQLAlchemyError, _sqlalchemy_handler)
    app.add_exception_handler(Exception, _unexpected_handler)
