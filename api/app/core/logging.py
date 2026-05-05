"""
File-based logging in ETL-stijl: drie categorieën, behoud van de laatste N
bestanden per categorie, één bestand per applicatiestart.

Categorieën
-----------
* `access`  — één regel per request (zoals een nginx access log)
* `error`   — uitzonderingen / 5xx
* `metrics` — periodieke flush van het in-memory metrics-dict (zie metrics.py)

Bestanden komen onder `<log_dir>/{cat}_<timestamp>.log`. Bij startup
prunen we automatisch de oudste tot er <= N overblijven per categorie.
"""

from __future__ import annotations

import datetime
import logging
import re
from logging.handlers import QueueHandler, QueueListener
from pathlib import Path
from queue import SimpleQueue
from typing import Iterable

from app.core.config import Settings


_ANSI = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")


class _StripAnsiFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return _ANSI.sub("", super().format(record))


def _ts() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def _prune_category(log_dir: Path, category: str, keep: int) -> None:
    files = sorted(
        log_dir.glob(f"{category}_*.log"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for old in files[keep:]:
        try:
            old.unlink()
        except OSError:
            pass


def _make_file_handler(
    log_dir: Path,
    category: str,
    level: int,
    fmt: str,
) -> logging.Handler:
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / f"{category}_{_ts()}.log"
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setLevel(level)
    handler.setFormatter(_StripAnsiFormatter(fmt))
    return handler


def configure_logging(settings: Settings) -> None:
    """
    Roep dit één keer bij applicatiestart. Idempotent: bestaande handlers
    worden niet gedupliceerd als deze functie meermaals wordt aangeroepen.
    """

    log_dir = Path(settings.log_dir)
    keep = settings.log_keep_latest

    for cat in ("access", "error", "metrics"):
        _prune_category(log_dir, cat, keep)

    fmt_full   = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
    fmt_access = "%(asctime)s | %(message)s"

    # Root: console + error file (warnings en hoger gaan ook naar error.log)
    root = logging.getLogger()
    if not getattr(root, "_depi_configured", False):
        root.setLevel(logging.INFO)

        console = logging.StreamHandler()
        console.setLevel(logging.INFO)
        console.setFormatter(logging.Formatter(fmt_full))
        root.addHandler(console)

        error_handler = _make_file_handler(log_dir, "error", logging.WARNING, fmt_full)
        root.addHandler(error_handler)

        root._depi_configured = True  # type: ignore[attr-defined]

    # Access en metrics zijn aparte loggers (propagate=False) zodat ze niet
    # in de console of error log terechtkomen.
    _attach_isolated(
        name="depi.access",
        handler=_make_file_handler(log_dir, "access", logging.INFO, fmt_access),
    )
    _attach_isolated(
        name="depi.metrics",
        handler=_make_file_handler(log_dir, "metrics", logging.INFO, fmt_full),
    )


def _attach_isolated(name: str, handler: logging.Handler) -> None:
    lg = logging.getLogger(name)
    if any(isinstance(h, logging.FileHandler) for h in lg.handlers):
        return  # al geconfigureerd
    lg.setLevel(handler.level)
    lg.addHandler(handler)
    lg.propagate = False
