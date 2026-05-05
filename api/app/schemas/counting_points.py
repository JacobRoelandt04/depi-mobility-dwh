"""Pydantic-modellen voor /counting-points."""

from __future__ import annotations

from datetime import date as Date
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import Period


class CountingPoint(BaseModel):
    counting_point_id:    str
    counting_point_name:  Optional[str] = None
    latitude:             Optional[float] = None
    longitude:            Optional[float] = None
    first_data:           Optional[Date]  = None
    granularity:          Optional[str]   = None
    directional:          Optional[bool]  = None
    direction_name_in:    Optional[str]   = None
    direction_name_out:   Optional[str]   = None
    municipality:         Optional[str]   = None
    province:             Optional[str]   = None


class CountsByPeriodResponse(BaseModel):
    counting_point_id:    str
    counting_point_name:  Optional[str] = None
    period:               Period
    period_start:         Date
    period_end:           Date
    total_counts:         int
    direction_in_counts:  int
    direction_out_counts: int

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "counting_point_id":    "GTL2",
            "counting_point_name":  "Coupure Links",
            "period":               "week",
            "period_start":         "2026-05-04",
            "period_end":           "2026-05-05",
            "total_counts":         3421,
            "direction_in_counts":  1820,
            "direction_out_counts": 1601,
        }
    })


class CountsByDateResponse(BaseModel):
    counting_point_id:    str
    counting_point_name:  Optional[str] = None
    date:                 Date          = Field(..., alias="date")
    total_counts:         int
    direction_in_counts:  int
    direction_out_counts: int

    model_config = ConfigDict(populate_by_name=True)


class CountsRangeRow(BaseModel):
    counting_point_id:    str
    date:                 Date
    total_counts:         int
    direction_in_counts:  int
    direction_out_counts: int


class CountsRangeResponse(BaseModel):
    counting_point_id: str
    from_date:         Date
    to_date:           Date
    rows:              list[CountsRangeRow]
