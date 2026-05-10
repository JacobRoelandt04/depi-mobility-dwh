from __future__ import annotations

import json
import logging
import threading
from copy import deepcopy
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

log = logging.getLogger("logger-bot.state")


def _today_iso() -> str:
    return date.today().isoformat()


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")


_DEFAULT_SCRAPER = {
    "seen_files": [],
    "last_run_at": None,
    "consecutive_fails": 0,
    "today": {
        "date": "",
        "runs": 0,
        "successes": 0,
        "fails": 0,
        "warnings": 0,
        "rows_total": 0,
        "errors": [],
    },
}

_DEFAULT_API = {
    "access_file": "",
    "access_offset": 0,
    "error_file": "",
    "error_offset": 0,
    "boots": [],
    "today": {
        "date": "",
        "requests": 0,
        "5xx": 0,
        "4xx": 0,
        "401": 0,
        "409": 0,
        "by_route": {},
        "slow_top": [],
    },
    "last_health": None,
    "last_unreachable": None,
}

_DEFAULT_ETL = {
    "log_file": "",
    "log_offset": 0,
    "lock_seen_at": None,
    "today": {
        "date": "",
        "refreshes": 0,
        "successes": 0,
        "fails": 0,
        "last_duration_ms": 0,
    },
}

_DEFAULT_BACKUP = {
    "seen_files": [],
    "today": {"date": "", "count": 0, "last_size_bytes": 0},
}


class State:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return self._fresh()
        try:
            return json.loads(self.path.read_text())
        except Exception:
            log.exception("could not load state, starting fresh")
            return self._fresh()

    @staticmethod
    def _fresh() -> dict[str, Any]:
        return {
            "scrapers": {
                name: deepcopy(_DEFAULT_SCRAPER)
                for name in ("bluebike", "meteo", "nmbs", "co2")
            },
            "api": deepcopy(_DEFAULT_API),
            "etl": deepcopy(_DEFAULT_ETL),
            "backup": deepcopy(_DEFAULT_BACKUP),
            "dwh_stats": {"yesterday": {}, "today_first_seen": {}, "today_last_seen": {}},
            "alerts_dedupe": {},
            "control_panel_msg_id": None,
            "last_digest_date": None,
        }

    def save(self) -> None:
        with self._lock:
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data, indent=2, sort_keys=True))
            tmp.replace(self.path)

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value

    def scraper(self, name: str) -> dict:
        sc = self._data.setdefault("scrapers", {})
        if name not in sc:
            sc[name] = deepcopy(_DEFAULT_SCRAPER)
        self._roll(sc[name]["today"], _DEFAULT_SCRAPER["today"])
        return sc[name]

    def api(self) -> dict:
        a = self._data.setdefault("api", deepcopy(_DEFAULT_API))
        self._roll(a["today"], _DEFAULT_API["today"])
        return a

    def etl(self) -> dict:
        e = self._data.setdefault("etl", deepcopy(_DEFAULT_ETL))
        self._roll(e["today"], _DEFAULT_ETL["today"])
        return e

    def backup(self) -> dict:
        b = self._data.setdefault("backup", deepcopy(_DEFAULT_BACKUP))
        self._roll(b["today"], _DEFAULT_BACKUP["today"])
        return b

    @staticmethod
    def _roll(today: dict, default: dict) -> None:
        if today.get("date") != _today_iso():
            today.clear()
            today.update(deepcopy(default))
            today["date"] = _today_iso()

    def should_alert(self, key: str, window_seconds: int) -> bool:
        last = self._data.setdefault("alerts_dedupe", {}).get(key)
        if not last:
            return True
        try:
            last_dt = datetime.fromisoformat(last)
        except ValueError:
            return True
        age = (datetime.now(timezone.utc).replace(tzinfo=None) - last_dt).total_seconds()
        return age >= window_seconds

    def mark_alerted(self, key: str) -> None:
        self._data.setdefault("alerts_dedupe", {})[key] = _now_iso()
