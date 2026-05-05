"""Pydantic-modellen voor /weather-stations."""

from __future__ import annotations

from datetime import date as Date
from typing import Optional

from pydantic import BaseModel, ConfigDict


class WeatherStation(BaseModel):
    weather_station_id:    str
    weather_station_name:  Optional[str] = None
    latitude:              Optional[float] = None
    longitude:             Optional[float] = None
    altitude:              Optional[float] = None
    municipality:          Optional[str] = None
    province:              Optional[str] = None


class WeatherDayResponse(BaseModel):
    weather_station_id:    str
    weather_station_name:  Optional[str] = None
    date:                  Date
    wind_speed_avg_10m:    Optional[float] = None
    wind_gusts_speed:      Optional[float] = None

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "weather_station_id":   "GENT_HOG",
            "weather_station_name": "Gent",
            "date":                 "2026-04-15",
            "wind_speed_avg_10m":   4.2,
            "wind_gusts_speed":     11.7,
        }
    })


class WeatherRangeRow(BaseModel):
    weather_station_id:    str
    date:                  Date
    temp_avg:              Optional[float] = None
    temp_min:              Optional[float] = None
    temp_max:              Optional[float] = None
    wind_speed_avg_10m:    Optional[float] = None
    wind_gusts_speed:      Optional[float] = None
    precip_quantity:       Optional[float] = None
    humidity_rel_avg:      Optional[float] = None
    pressure:              Optional[float] = None
    sun_duration:          Optional[float] = None


class WeatherRangeResponse(BaseModel):
    weather_station_id: str
    from_date:          Date
    to_date:            Date
    rows:               list[WeatherRangeRow]
