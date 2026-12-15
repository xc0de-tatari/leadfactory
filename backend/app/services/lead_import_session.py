"""Server-Session für Chunk-Import (Dedup-State über mehrere Requests)."""

from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

SESSION_DIR = Path(__file__).resolve().parents[2] / "data" / "import_sessions"
SESSION_TTL_SEC = 6 * 3600
_TOKEN_RE = re.compile(r"^[a-f0-9]{32}$")


def _ensure_dir() -> Path:
    SESSION_DIR.mkdir(parents=True, exist_ok=True)
    return SESSION_DIR


def _purge_expired() -> None:
    cutoff = time.time() - SESSION_TTL_SEC
    try:
        for path in SESSION_DIR.glob("*.json"):
            try:
                if path.stat().st_mtime < cutoff:
                    path.unlink(missing_ok=True)
            except OSError:
                pass
    except OSError:
        pass


def create_session(tenant_id: str, meta: Dict[str, Any]) -> str:
    _ensure_dir()
    _purge_expired()
    token = uuid.uuid4().hex
    payload = {
        "tenant_id": tenant_id,
        "meta": meta,
        "batch_seen": [],
        "imported_lead_ids": [],
        "totals": {
            "imported": 0,
            "skipped": 0,
            "duplicates_skipped": 0,
            "invalid_email_skipped": 0,
        },
        "created_at": time.time(),
    }
    (SESSION_DIR / f"{token}.json").write_text(json.dumps(payload), encoding="utf-8")
    return token


def load_session(session_id: str, tenant_id: str) -> Dict[str, Any]:
    if not _TOKEN_RE.fullmatch(session_id or ""):
        raise ValueError("Ungültige Import-Session.")
    path = SESSION_DIR / f"{session_id}.json"
    if not path.is_file():
        raise ValueError("Import-Session abgelaufen — bitte Import erneut starten.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if time.time() - data.get("created_at", 0) > SESSION_TTL_SEC:
        path.unlink(missing_ok=True)
        raise ValueError("Import-Session abgelaufen — bitte Import erneut starten.")
    if str(data.get("tenant_id")) != str(tenant_id):
        raise ValueError("Import-Session gehört zu einem anderen Workspace.")
    return data


def save_session(session_id: str, data: Dict[str, Any]) -> None:
    path = SESSION_DIR / f"{session_id}.json"
    path.write_text(json.dumps(data), encoding="utf-8")


def delete_session(session_id: str) -> None:
    try:
        (SESSION_DIR / f"{session_id}.json").unlink(missing_ok=True)
    except OSError:
        pass


def batch_seen_set(data: Dict[str, Any]) -> Set[str]:
    return set(data.get("batch_seen") or [])


def persist_batch_seen(data: Dict[str, Any], batch_seen: Set[str]) -> None:
    data["batch_seen"] = sorted(batch_seen)


def append_totals(data: Dict[str, Any], delta: Dict[str, int], new_ids: List[int]) -> Dict[str, int]:
    totals = data.setdefault("totals", {})
    for key in ("imported", "skipped", "duplicates_skipped", "invalid_email_skipped"):
        totals[key] = int(totals.get(key, 0)) + int(delta.get(key, 0))
    ids: List[int] = data.setdefault("imported_lead_ids", [])
    ids.extend(new_ids)
    return totals
