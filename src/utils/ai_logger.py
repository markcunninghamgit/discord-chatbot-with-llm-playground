import json
import os
from datetime import datetime
from pathlib import Path
from uuid import uuid4


LOG_DIR = Path("logs") / "ai_requests"
LOG_DIR.mkdir(parents=True, exist_ok=True)


def _unique_name(prefix: str) -> Path:
    ts = datetime.utcnow().strftime("%Y%m%dT%H%M%S%fZ")
    uid = uuid4().hex[:8]
    return LOG_DIR / f"{prefix}_{ts}_{uid}.json"


def write_request_response(prefix: str, request_obj, response_obj):
    """Write a combined request+response JSON file for inspection.

    The file contains: {"request": ..., "response": ..., "meta": {...}}
    """
    p = _unique_name(prefix)
    payload = {
        "meta": {"created_at": datetime.utcnow().isoformat() + "Z"},
        "request": request_obj,
        "response": response_obj,
    }
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    return str(p)
