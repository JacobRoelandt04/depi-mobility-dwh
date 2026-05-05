"""Pydantic-modellen voor /bluebike-stations."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class BlueBikeStation(BaseModel):
    bluebike_station_key: int
    station_name:         Optional[str] = None
    address:              Optional[str] = None
    latitude:             Optional[float] = None
    longitude:            Optional[float] = None
    capacity:             Optional[int] = None
    min_rate:             Optional[float] = None
    min_rate_ebike:       Optional[float] = None
    municipality:         Optional[str] = None
    province:             Optional[str] = None


class BlueBikeExtremesRow(BaseModel):
    bluebike_station_key: int
    station_name:         Optional[str] = None
    station_address:      Optional[str] = None
    capacity:             Optional[int] = None
    window_start:         datetime
    window_end:           datetime
    min_available_bikes:  Optional[int] = None
    max_available_bikes:  Optional[int] = None
    min_available_ebikes: Optional[int] = None
    max_available_ebikes: Optional[int] = None
    sample_count:         int


class BlueBikeExtremesResponse(BaseModel):
    days:        int
    window_start: datetime
    window_end:   datetime
    stations:    list[BlueBikeExtremesRow]

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "days": 7,
            "window_start": "2026-04-28T12:00:00",
            "window_end":   "2026-05-05T12:00:00",
            "stations": [
                {
                    "bluebike_station_key": 12,
                    "station_name":         "Gent-Sint-Pieters",
                    "station_address":      "Koningin Maria Hendrikaplein",
                    "capacity":             80,
                    "window_start": "2026-04-28T12:00:00",
                    "window_end":   "2026-05-05T12:00:00",
                    "min_available_bikes": 3,
                    "max_available_bikes": 72,
                    "min_available_ebikes": 0,
                    "max_available_ebikes": 12,
                    "sample_count": 10080,
                }
            ],
        }
    })
