"""
/dwh  — geforceerde refresh van het volledige DWH.

Beveiligd met een API key (header X-API-Key). De refresh wordt synchroon
uitgevoerd: de client wacht tot de ETL klaar is en krijgt een summary.

We hergebruiken de bestaande Python ETL (`dwh/etl/main.py::run_dwh_update`)
in plaats van de logica te dupliceren. Gelijktijdige refreshes worden
voorkomen via een lock-bestand op disk.
"""

from __future__ import annotations

import datetime as dt
import importlib
import logging
import os
import sys
import time
from pathlib import Path

from fastapi import APIRouter, Depends

from app.core.auth import require_api_key
from app.core.config import Settings, get_settings
from app.core.errors import ApiError, ConflictError
from app.schemas.meta import DwhRefreshResponse


router = APIRouter(prefix="/dwh", tags=["dwh"])
log = logging.getLogger("depi.dwh")


def _project_root() -> Path:
    """`api/` ligt onder de project root — twee niveaus omhoog."""
    return Path(__file__).resolve().parents[3]


def _import_etl():
    """
    Laat `dwh/etl/main.py` laden met de juiste sys.path én cwd zodat
    sibling-imports (db_config, util, etl_*) blijven werken én
    `pyprojroot.here()` de project root correct resolved naar /srv
    (en niet naar /srv/api waar requirements.txt als marker fungeert).
    """
    etl_dir = _project_root() / "dwh" / "etl"
    if not etl_dir.exists():
        raise ApiError(
            "etl_module_not_found",
            f"ETL-module niet gevonden onder '{etl_dir}'.",
            status_code=500,
        )
    if str(etl_dir) not in sys.path:
        sys.path.insert(0, str(etl_dir))

    # CRUCIAAL: chdir vóór de import zodat pyprojroot.here()
    # vanuit etl/ omhoog wandelt (etl -> dwh -> /srv) en de .here
    # marker pakt i.p.v. requirements.txt in /srv/api.
    prev = os.getcwd()
    os.chdir(etl_dir)
    try:
        if "main" in sys.modules:
            importlib.reload(sys.modules["main"])
        return importlib.import_module("main")
    finally:
        os.chdir(prev)


def _acquire_lock(lock_path: Path) -> int:
    """Atomair lock-bestand maken; returnt fd."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError:
        raise ConflictError(
            "refresh_in_progress",
            "Een DWH-refresh loopt reeds. Probeer later opnieuw.",
            details={"lock_path": str(lock_path)},
        )
    os.write(fd, f"pid={os.getpid()} started={dt.datetime.now().isoformat()}\n".encode())
    return fd


def _release_lock(fd: int, lock_path: Path) -> None:
    try:
        os.close(fd)
    except OSError:
        pass
    try:
        lock_path.unlink(missing_ok=True)
    except OSError:
        pass


@router.post(
    "/refresh",
    response_model=DwhRefreshResponse,
    summary="Forceer een volledige DWH-update (vereist API key)",
    description=(
        "Trigger handmatig de volledige ETL-pipeline (alle dim + fact tabellen). "
        "Synchroon: de response volgt pas wanneer de ETL klaar is. "
        "Beschermd met `X-API-Key`."
    ),
    dependencies=[Depends(require_api_key)],
    status_code=200,
    responses={
        401: {"description": "API key ontbreekt of is ongeldig."},
        409: {"description": "Refresh loopt reeds."},
        500: {"description": "Onverwachte fout in ETL."},
    },
)
def refresh_dwh(settings: Settings = Depends(get_settings)) -> DwhRefreshResponse:
    log.info("DWH refresh aangevraagd door geauthenticeerde client")

    lock_path = settings.dwh_refresh_lock_path
    fd = _acquire_lock(lock_path)

    started_at = dt.datetime.now()
    perf_start = time.perf_counter()
    log_file_path: str | None = None
    try:
        etl_main = _import_etl()
        # Werkdirectory tijdelijk veranderen naar etl/ — zo werken
        # `pyprojroot.here()` paden in de ETL precies zoals normaal
        prev_cwd = os.getcwd()
        os.chdir(_project_root() / "dwh" / "etl")
        try:
            # Roept setup + run + teardown van de ETL logging aan, identiek
            # aan een `python main.py` invocatie. Returnt het pad van het
            # zojuist geschreven main_<ts>.log bestand.
            log_file_path = etl_main.run_dwh_update_with_logs(quiet=True)
        finally:
            os.chdir(prev_cwd)
    except Exception as exc:
        log.error("DWH refresh gefaald: %s", exc, exc_info=True)
        raise ApiError(
            "dwh_refresh_failed",
            f"DWH-update gefaald: {exc}",
            status_code=500,
            details={"log_file": log_file_path} if log_file_path else None,
        )
    finally:
        _release_lock(fd, lock_path)

    finished_at = dt.datetime.now()
    duration_ms = (time.perf_counter() - perf_start) * 1000
    log.info("DWH refresh voltooid in %.0fms (log=%s)", duration_ms, log_file_path)

    return DwhRefreshResponse(
        status="ok",
        started_at=started_at,
        finished_at=finished_at,
        duration_ms=round(duration_ms, 2),
        log_file=log_file_path,
        message="DWH succesvol geüpdatet.",
    )
