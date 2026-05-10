from __future__ import annotations

import logging
import re
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import aiohttp

from config import settings
from state import State

log = logging.getLogger("logger-bot.watch")


def _epoch_iso(epoch: float) -> str:
    """Naive UTC ISO string, consistent with _utcnow() so subtraction works."""
    return (
        datetime.fromtimestamp(epoch, tz=timezone.utc)
        .replace(tzinfo=None)
        .isoformat(timespec="seconds")
    )

ANSI_RE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")
_FOUT_RE = re.compile(r"\[\s*FOUT\s*\]")
_SUCCES_RE = re.compile(r"\[\s*SUCCES\s*\]")
_WAARSCH_RE = re.compile(r"\[\s*WAARSCHUWING\s*\]")
_RESULT_AANTAL_RE = re.compile(r"Aantal\s+stations\s*:?\s*(\d+)", re.I)
_ETL_FAIL_RE = re.compile(r"Traceback|FOUT|gefaald|Exception", re.I)
_ACCESS_RE = re.compile(
    r"^(?P<ts>\S+\s\S+)\s\|\s(?P<client>\S+)\s(?P<method>\S+)\s(?P<route>\S+)\s*"
    r"(?P<query>.*?)\s*->\s(?P<status>\d+)\s+in\s+(?P<ms>[\d.]+)ms\s*$"
)

_SCRAPER_DIRS = ("bluebike", "meteo", "nmbs", "co2")
_FILE_QUIET_SECONDS = 30


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _clean(text: str) -> str:
    return ANSI_RE.sub("", text)


def _list_logs(directory: Path, pattern: str = "*.log") -> list[Path]:
    if not directory.exists():
        return []
    return sorted(directory.glob(pattern), key=lambda p: p.stat().st_mtime)


def _newest(files: list[Path]) -> Path | None:
    return files[-1] if files else None


def _read_new(path: Path, offset: int) -> tuple[list[str], int]:
    """Read bytes from `offset` to EOF. Restart from 0 on truncation."""
    try:
        size = path.stat().st_size
    except OSError:
        return [], offset
    if size < offset:
        offset = 0
    if size == offset:
        return [], offset
    with path.open("rb") as fh:
        fh.seek(offset)
        chunk = fh.read()
        new_offset = fh.tell()
    text = chunk.decode("utf-8", errors="replace")
    lines = text.splitlines()
    if chunk and not chunk.endswith(b"\n") and lines:
        # Last line might be partial; rewind to before it.
        last_len = len(lines[-1].encode("utf-8"))
        new_offset -= last_len
        lines = lines[:-1]
    return lines, new_offset


# ---------- Scrapers ----------

class ScraperWatcher:
    def __init__(self, state: State, alerts):
        self.state = state
        self.alerts = alerts

    async def tick(self) -> None:
        for name in _SCRAPER_DIRS:
            await self._tick_one(name)

    async def _tick_one(self, name: str) -> None:
        directory = settings.scrape_log_root / name
        st = self.state.scraper(name)
        files = _list_logs(directory, "*.log")
        seen = set(st["seen_files"])
        for f in files:
            if f.name in seen:
                continue
            await self._process_file(name, f, st)

        last = st.get("last_run_at")
        if last:
            try:
                last_dt = datetime.fromisoformat(last)
            except ValueError:
                return
            expected_min = settings.scraper_intervals.get(name, 60)
            allowed_s = expected_min * 60 * settings.scraper_silence_alert_multiplier
            age_s = (_utcnow() - last_dt).total_seconds()
            if age_s > allowed_s:
                await self.alerts.scraper_silent(name, last_dt, age_s)

    async def _process_file(self, name: str, path: Path, st: dict) -> None:
        try:
            stat = path.stat()
        except OSError:
            return
        # File still being written (mtime fresh) → skip until next tick.
        # Use time.time() against st_mtime (both real epoch seconds, no tz traps).
        if time.time() - stat.st_mtime < _FILE_QUIET_SECONDS:
            return

        # Always mark seen + update last_run_at to newest mtime among processed.
        st["seen_files"].append(path.name)
        st["seen_files"] = st["seen_files"][-200:]
        new_iso = _epoch_iso(stat.st_mtime)
        if not st.get("last_run_at") or new_iso > st["last_run_at"]:
            st["last_run_at"] = new_iso

        # Counters reflect TODAY only. Old log files (from previous days, e.g.
        # weekly meteo or pre-bot bluebike runs) get marked seen but skipped.
        file_date = datetime.fromtimestamp(stat.st_mtime).date()
        if file_date != date.today():
            log.info(
                "scraper %s file=%s skipped (date=%s != today)",
                name, path.name, file_date,
            )
            return

        try:
            text = _clean(path.read_text(errors="replace"))
        except OSError:
            return

        fout = len(_FOUT_RE.findall(text))
        succes = len(_SUCCES_RE.findall(text))
        warn = len(_WAARSCH_RE.findall(text))
        m_aantal = _RESULT_AANTAL_RE.search(text)
        rows = int(m_aantal.group(1)) if m_aantal else 0

        if fout > 0 and succes == 0:
            outcome = "fail"
        elif fout > 0:
            outcome = "partial"
        elif succes == 0:
            outcome = "empty"
        else:
            outcome = "ok"

        t = st["today"]
        t["runs"] += 1
        t["rows_total"] += rows
        t["warnings"] += warn

        if outcome == "ok":
            t["successes"] += 1
            st["consecutive_fails"] = 0
        else:
            t["fails"] += 1
            st["consecutive_fails"] += 1
            err_msg = self._first_error(text)
            t["errors"].append({"file": path.name, "msg": err_msg})
            t["errors"] = t["errors"][-10:]
            if st["consecutive_fails"] >= settings.scraper_fail_alert_after:
                await self.alerts.scraper_failing(
                    name, st["consecutive_fails"], err_msg, path.name
                )

        log.info(
            "scraper %s parsed=%s outcome=%s rows=%s fout=%s",
            name, path.name, outcome, rows, fout,
        )

    @staticmethod
    def _first_error(text: str) -> str:
        for line in text.splitlines():
            if "FOUT" in line:
                return line.strip()[-180:]
        return ""


# ---------- API logs ----------

class ApiLogWatcher:
    def __init__(self, state: State, alerts):
        self.state = state
        self.alerts = alerts

    async def tick(self) -> None:
        await self._tick_access()
        await self._tick_error()

    async def _tick_access(self) -> None:
        files = _list_logs(settings.api_log_dir, "access_*.log")
        if not files:
            return
        a = self.state.api()
        latest = _newest(files)
        if a["access_file"] and a["access_file"] != latest.name:
            a["boots"].append(_utcnow().isoformat(timespec="seconds"))
            a["boots"] = a["boots"][-50:]
            await self.alerts.api_restarted(latest.name)
            a["access_offset"] = 0

        a["access_file"] = latest.name
        new_lines, off = _read_new(latest, a["access_offset"])
        a["access_offset"] = off

        burst_5xx = 0
        for raw in new_lines:
            line = _clean(raw.strip())
            m = _ACCESS_RE.match(line)
            if not m:
                continue
            status = int(m.group("status"))
            route = m.group("route")
            method = m.group("method")
            ms = float(m.group("ms"))
            key = f"{method} {route}"

            t = a["today"]
            t["requests"] += 1
            br = t["by_route"].setdefault(
                key, {"count": 0, "sum_ms": 0.0, "max_ms": 0.0, "errors": 0}
            )
            br["count"] += 1
            br["sum_ms"] += ms
            br["max_ms"] = max(br["max_ms"], ms)

            if status >= 500:
                t["5xx"] += 1
                br["errors"] += 1
                burst_5xx += 1
            elif status >= 400:
                t["4xx"] += 1
                if status == 401:
                    t["401"] += 1
                elif status == 409:
                    t["409"] += 1
                    if route.endswith("/dwh/refresh"):
                        await self.alerts.refresh_conflict()

            if ms > settings.api_slow_ms:
                t["slow_top"].append(
                    {"route": key, "ms": ms, "status": status, "ts": m.group("ts")}
                )
                t["slow_top"] = sorted(t["slow_top"], key=lambda x: -x["ms"])[:10]
                await self.alerts.api_slow(key, ms)

        if burst_5xx >= settings.api_5xx_burst:
            await self.alerts.api_5xx_surge(burst_5xx)

    async def _tick_error(self) -> None:
        files = _list_logs(settings.api_log_dir, "error_*.log")
        if not files:
            return
        a = self.state.api()
        latest = _newest(files)
        if a["error_file"] != latest.name:
            a["error_file"] = latest.name
            a["error_offset"] = 0
        new_lines, off = _read_new(latest, a["error_offset"])
        a["error_offset"] = off
        for raw in new_lines:
            line = _clean(raw.strip())
            if not line:
                continue
            if "Traceback" in line or "ERROR" in line.upper():
                await self.alerts.api_error(line[:300])


# ---------- ETL ----------

class EtlWatcher:
    def __init__(self, state: State, alerts):
        self.state = state
        self.alerts = alerts

    async def tick(self) -> None:
        e = self.state.etl()
        await self._watch_lock(e)
        await self._watch_logs(e)

    async def _watch_lock(self, e: dict) -> None:
        path = settings.lock_file
        if path.exists():
            try:
                mtime = path.stat().st_mtime
            except OSError:
                return
            if not e["lock_seen_at"]:
                e["lock_seen_at"] = _epoch_iso(mtime)
            else:
                try:
                    seen = datetime.fromisoformat(e["lock_seen_at"])
                except ValueError:
                    return
                age = (_utcnow() - seen).total_seconds()
                if age > 600:
                    await self.alerts.refresh_lock_stuck(int(age))
        else:
            e["lock_seen_at"] = None

    async def _watch_logs(self, e: dict) -> None:
        files = _list_logs(settings.etl_log_dir, "main_*.log")
        if not files:
            return
        latest = _newest(files)
        if latest.name != e["log_file"]:
            e["log_file"] = latest.name
            e["log_offset"] = 0
            e["today"]["refreshes"] += 1
            await self.alerts.refresh_started(latest.name)
        new_lines, off = _read_new(latest, e["log_offset"])
        e["log_offset"] = off
        any_fail = False
        finished = False
        for raw in new_lines:
            line = _clean(raw.strip())
            if not line:
                continue
            if _ETL_FAIL_RE.search(line):
                any_fail = True
            if "DWH update voltooid" in line:
                finished = True
        if finished:
            if any_fail:
                e["today"]["fails"] += 1
                await self.alerts.refresh_failed(latest.name)
            else:
                e["today"]["successes"] += 1
                await self.alerts.refresh_succeeded(latest.name)


# ---------- API health poller ----------

class ApiHealthPoller:
    def __init__(self, state: State, alerts):
        self.state = state
        self.alerts = alerts
        self._session: aiohttp.ClientSession | None = None

    async def _sess(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def tick(self) -> None:
        a = self.state.api()
        sess = await self._sess()
        try:
            async with sess.get(
                f"{settings.api_base_url}/health",
                timeout=aiohttp.ClientTimeout(total=5),
            ) as resp:
                if resp.status == 200:
                    a["last_health"] = _utcnow().isoformat(timespec="seconds")
                    a["last_unreachable"] = None
                else:
                    await self.alerts.api_unhealthy(resp.status)
        except Exception as exc:
            if not a.get("last_unreachable"):
                a["last_unreachable"] = _utcnow().isoformat(timespec="seconds")
                await self.alerts.api_unreachable(str(exc))

        try:
            async with sess.get(
                f"{settings.api_base_url}/dwh/stats",
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                if resp.status == 200:
                    payload = await resp.json()
                    self._capture_dwh_stats(payload)
        except Exception:
            pass

    def _capture_dwh_stats(self, payload: Any) -> None:
        rows: dict[str, int] = {}
        if isinstance(payload, dict) and "tables" in payload:
            payload = payload["tables"]
        if isinstance(payload, list):
            for item in payload:
                if isinstance(item, dict):
                    name = item.get("table") or item.get("name")
                    rc = item.get("rows") or item.get("row_count") or item.get("count")
                    if name and rc is not None:
                        rows[name] = int(rc)
        elif isinstance(payload, dict):
            for k, v in payload.items():
                if isinstance(v, int):
                    rows[k] = v
        if not rows:
            return
        ds = self.state.get("dwh_stats", {})
        if not ds.get("today_first_seen"):
            ds["today_first_seen"] = rows
        ds["today_last_seen"] = rows
        self.state.set("dwh_stats", ds)


# ---------- Backup watcher ----------

class BackupWatcher:
    def __init__(self, state: State, alerts):
        self.state = state
        self.alerts = alerts

    async def tick(self) -> None:
        directory = settings.backup_dir
        if not directory.exists():
            return
        b = self.state.backup()
        seen = set(b["seen_files"])
        files = sorted(directory.glob("*"), key=lambda p: p.stat().st_mtime)
        for f in files:
            if f.name in seen or not f.is_file():
                continue
            try:
                sz = f.stat().st_size
            except OSError:
                continue
            b["today"]["count"] += 1
            b["today"]["last_size_bytes"] = sz
            b["seen_files"].append(f.name)
            await self.alerts.backup_completed(f.name, sz)
        b["seen_files"] = b["seen_files"][-100:]
