"""Pydantic-modellen voor /co2-stations."""

from __future__ import annotations

from datetime import date as Date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class Co2Station(BaseModel):
    station_id:      int
    station_name:    Optional[str] = None
    is_mobile:       Optional[bool] = None
    is_monitor:      Optional[bool] = None
    owner_name:      Optional[str] = None
    provider_name:   Optional[str] = None
    last_seen:       Optional[datetime] = None
    is_active:       Optional[bool] = None
    municipality:    Optional[str] = None
    province:        Optional[str] = None


class Co2Sensor(BaseModel):
    sensor_id:              int
    parameter_name:         Optional[str] = None
    parameter_units:        Optional[str] = None
    parameter_display_name: Optional[str] = None


class Co2StationDetail(Co2Station):
    sensors: list[Co2Sensor] = []


class Co2MeasurementRow(BaseModel):
    sensor_id:              int
    parameter_name:         Optional[str] = None
    parameter_units:        Optional[str] = None
    parameter_display_name: Optional[str] = None
    avg_value:              Optional[float] = None
    min_value:              Optional[float] = None
    max_value:              Optional[float] = None
    total_observations:     int


class Co2MeasurementsByDayResponse(BaseModel):
    station_id:   int
    date:         Date
    measurements: list[Co2MeasurementRow]

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "station_id": 3126,
            "date": "2026-01-01",
            "measurements": [
                {
                    "sensor_id": 12446,
                    "parameter_name": "o3",
                    "parameter_units": "µg/m³",
                    "parameter_display_name": "O₃ mass",
                    "avg_value": 27.0,
                    "min_value": 20.5,
                    "max_value": 33.5,
                    "total_observations": 24,
                }
            ],
        }
    })
