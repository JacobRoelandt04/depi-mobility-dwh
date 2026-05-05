"""Algemene Pydantic-modellen + enum's."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Period(str, Enum):
    day = "day"
    week = "week"
    month = "month"
    year = "year"


class ErrorEnvelope(BaseModel):
    error: str = Field(..., examples=["counting_point_not_found"])
    message: str = Field(..., examples=["Telpaal '999' bestaat niet."])
    details: dict[str, Any] | None = None

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "error": "counting_point_not_found",
            "message": "Telpaal '999' bestaat niet.",
            "details": {"counting_point_id": "999"},
        }
    })


class HealthResponse(BaseModel):
    status: str = "ok"
    name: str
    version: str
    environment: str
    db_reachable: bool
