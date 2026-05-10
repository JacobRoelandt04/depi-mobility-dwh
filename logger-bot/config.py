from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()


def _path(env: str, default: str) -> Path:
    return Path(os.environ.get(env, default)).expanduser().resolve()


def _int(env: str, default: int) -> int:
    return int(os.environ.get(env, str(default)))


def _opt_int(env: str) -> int | None:
    v = os.environ.get(env)
    return int(v) if v else None


@dataclass(frozen=True)
class Settings:
    discord_token: str
    alert_channel_id: int
    control_channel_id: int
    guild_id: int | None

    repo_root: Path
    api_log_dir: Path
    etl_log_dir: Path
    scrape_log_root: Path
    backup_dir: Path
    lock_file: Path
    state_file: Path

    api_base_url: str
    api_key: str | None

    digest_hour: int
    digest_minute: int
    timezone: ZoneInfo

    tick_seconds: int
    scraper_intervals: dict[str, int]
    scraper_fail_alert_after: int
    scraper_silence_alert_multiplier: float
    api_5xx_burst: int
    api_slow_ms: float
    dedup_window_minutes: int


def load_settings() -> Settings:
    repo_root = _path("REPO_ROOT", str(Path(__file__).resolve().parent.parent))
    return Settings(
        discord_token=os.environ["DISCORD_TOKEN"],
        alert_channel_id=int(os.environ["ALERT_CHANNEL_ID"]),
        control_channel_id=int(
            os.environ.get("CONTROL_CHANNEL_ID") or os.environ["ALERT_CHANNEL_ID"]
        ),
        guild_id=_opt_int("GUILD_ID"),
        repo_root=repo_root,
        # Production API container writes to /srv/logs/api (Dockerfile sets
        # LOG_DIR=/srv/logs/api), mounted host-side at <repo>/logs/api/.
        # Override via env if running uvicorn locally with cwd=api/ (logs land
        # under <repo>/api/logs/api/ in that case).
        api_log_dir=_path("API_LOG_DIR", str(repo_root / "logs" / "api")),
        etl_log_dir=_path("ETL_LOG_DIR", str(repo_root / "logs" / "etl")),
        scrape_log_root=_path("SCRAPE_LOG_ROOT", str(repo_root / "logs")),
        backup_dir=_path("BACKUP_DIR", str(repo_root / "dwh" / "backups")),
        lock_file=_path(
            "LOCK_FILE", str(repo_root / "api" / "logs" / "api" / "dwh_refresh.lock")
        ),
        state_file=_path(
            "STATE_FILE", str(Path(__file__).resolve().parent / "data" / "state.json")
        ),
        api_base_url=os.environ.get("API_BASE_URL", "http://localhost:8000").rstrip("/"),
        api_key=os.environ.get("API_KEY") or None,
        digest_hour=_int("DIGEST_HOUR", 8),
        digest_minute=_int("DIGEST_MINUTE", 0),
        timezone=ZoneInfo(os.environ.get("TZ", "Europe/Brussels")),
        tick_seconds=_int("TICK_SECONDS", 60),
        scraper_intervals={
            "bluebike": _int("INTERVAL_BLUEBIKE", 5),
            "meteo": _int("INTERVAL_METEO", 60 * 24),
            "nmbs": _int("INTERVAL_NMBS", 60),
            "co2": _int("INTERVAL_CO2", 60 * 24),
        },
        scraper_fail_alert_after=_int("SCRAPER_FAIL_ALERT_AFTER", 3),
        scraper_silence_alert_multiplier=float(
            os.environ.get("SCRAPER_SILENCE_MULT", "3")
        ),
        api_5xx_burst=_int("API_5XX_BURST", 5),
        api_slow_ms=float(os.environ.get("API_SLOW_MS", "2000")),
        dedup_window_minutes=_int("DEDUP_WINDOW_MIN", 30),
    )


try:
    settings = load_settings()
except KeyError as e:
    raise SystemExit(f"Missing env var {e}. See .env.example.")
