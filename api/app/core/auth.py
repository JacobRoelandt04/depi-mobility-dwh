"""API key auth — alleen vereist voor mutating / dure endpoints."""

from __future__ import annotations

import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader

from app.core.config import Settings, get_settings


_header_scheme = APIKeyHeader(
    name="X-API-Key",
    description="API key vereist voor beschermde operaties (zoals POST /dwh/refresh).",
    auto_error=False,
)


def require_api_key(
    provided: str | None = Depends(_header_scheme),
    settings: Settings = Depends(get_settings),
) -> None:
    """Dependency die 401 raised als de juiste header ontbreekt."""
    expected = settings.api_key
    if not provided or not secrets.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error": "missing_or_invalid_api_key",
                "message": (
                    "API key ontbreekt of is ongeldig. "
                    f"Voorzie de '{settings.api_key_header}' header."
                ),
            },
            headers={"WWW-Authenticate": "ApiKey"},
        )
