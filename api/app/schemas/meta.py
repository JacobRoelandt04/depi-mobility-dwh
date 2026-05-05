"""Schemas voor /metrics en /dwh."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class OperationMetric(BaseModel):
    operation:    str
    method:       str
    route:        str
    count:        int
    avg_ms:       float
    max_ms:       float
    errors:       int
    last_status:  int


class MetricsResponse(BaseModel):
    uptime_seconds:  float
    operation_count: int
    operations:      list[OperationMetric]


class DwhRefreshResponse(BaseModel):
    status:        str
    started_at:    datetime
    finished_at:   datetime
    duration_ms:   float
    log_file:      Optional[str] = None
    message:       str


class DwhStatsRow(BaseModel):
    table_name: str
    row_count:  int


class DwhStatsResponse(BaseModel):
    tables: list[DwhStatsRow]
