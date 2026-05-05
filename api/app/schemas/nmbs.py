"""Pydantic-modellen voor /nmbs-stations (bonus)."""

from __future__ import annotations

from datetime import date as Date
from typing import Optional

from pydantic import BaseModel


class NMBSStation(BaseModel):
    nmbs_station_key: int
    station_name:     Optional[str] = None
    latitude:         Optional[float] = None
    longitude:        Optional[float] = None
    municipality:     Optional[str] = None
    province:         Optional[str] = None


class NMBSArrivalsByDayResponse(BaseModel):
    nmbs_station_key: int
    station_name:     Optional[str] = None
    date:             Date
    total_arrivals:   int
    sample_count:     int
