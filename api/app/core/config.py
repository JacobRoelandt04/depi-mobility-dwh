"""
Configuratie geladen vanuit environment variables (.env ondersteund).

We gebruiken pydantic-settings zodat we typed access en validatie krijgen.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- App ---
    app_name: str = "DEPI Web API"
    app_version: str = "1.0.0"
    environment: str = Field(default="dev", description="dev | prod")
    docs_url: str = "/docs"
    redoc_url: str = "/redoc"
    openapi_url: str = "/openapi.json"

    # --- Database ---
    db_user: str = "sa"
    db_pass: str = ""
    db_host: str = "localhost"
    db_port: int = 1433
    db_name: str = "DWH"
    odbc_driver: str = Field(
        default="ODBC Driver 18 for SQL Server",
        description="Lokale dev kan 17 zijn; container heeft 18.",
    )
    db_trust_server_certificate: bool = True
    db_pool_size: int = 5
    db_pool_recycle_seconds: int = 1800
    db_query_timeout_seconds: int = 30

    # --- Auth ---
    api_key: str = Field(
        default="change-me",
        description="Sleutel voor beschermde endpoints (POST /dwh/refresh).",
    )
    api_key_header: str = "X-API-Key"

    # --- Logging ---
    log_dir: Path = Path("logs/api")
    log_keep_latest: int = 10
    log_metrics_flush_seconds: int = 60

    # --- DWH refresh ---
    dwh_etl_path: Path = Field(
        default=Path("dwh/etl"),
        description="Pad naar de ETL-module (relatief aan project root).",
    )
    dwh_refresh_lock_path: Path = Path("logs/api/dwh_refresh.lock")


@lru_cache
def get_settings() -> Settings:
    return Settings()
