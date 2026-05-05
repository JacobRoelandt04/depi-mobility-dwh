"""
Genereer ../openapi.json vanuit de live FastAPI app.

Gebruik (vanuit api/):
    python scripts/dump_openapi.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    here = Path(__file__).resolve().parent.parent  # api/
    sys.path.insert(0, str(here))

    from app.main import create_app  # noqa: E402

    app = create_app()
    spec = app.openapi()

    out = here / "openapi.json"
    out.write_text(json.dumps(spec, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"openapi.json geschreven naar {out} ({len(spec.get('paths', {}))} paths)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
