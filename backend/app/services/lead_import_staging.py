"""Temporäre Ablage für große Import-Dateien (statt Base64 im Job-Config)."""

from __future__ import annotations

import re
import time
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile

STAGING_DIR = Path(__file__).resolve().parents[2] / "data" / "import_staging"
STAGING_TTL_SEC = 24 * 3600
_TOKEN_RE = re.compile(r"^[a-f0-9]{32}$")


def ensure_staging_dir() -> Path:
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    return STAGING_DIR


def _purge_expired_staging() -> None:
    """Alte Staging-Dateien entfernen (Preview ohne Start)."""
    cutoff = time.time() - STAGING_TTL_SEC
    try:
        for path in STAGING_DIR.iterdir():
            if not path.is_file() or path.name == ".gitkeep":
                continue
            try:
                if path.stat().st_mtime < cutoff:
                    path.unlink(missing_ok=True)
            except OSError:
                pass
    except OSError:
        pass


async def stage_upload_file(
    file: UploadFile,
    filename: str,
    *,
    max_bytes: int,
) -> tuple[str, int]:
    """Streamt Upload auf Disk — liefert (staging_token, size_bytes)."""
    ensure_staging_dir()
    _purge_expired_staging()
    ext = (filename.rsplit(".", 1)[-1] if "." in filename else "csv").lower()
    if ext not in ("csv", "xlsx", "xls"):
        ext = "csv"
    token = uuid.uuid4().hex
    path = STAGING_DIR / f"{token}.{ext}"
    size = 0
    try:
        with path.open("wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > max_bytes:
                    raise HTTPException(
                        400,
                        f"Datei ist zu groß (max. {max_bytes // (1024 * 1024)} MB).",
                    )
                out.write(chunk)
    except HTTPException:
        path.unlink(missing_ok=True)
        raise
    except OSError as e:
        path.unlink(missing_ok=True)
        raise HTTPException(500, "Import-Datei konnte nicht gespeichert werden.") from e

    if size == 0:
        path.unlink(missing_ok=True)
        raise HTTPException(400, "Datei ist leer.")
    return token, size


def write_staging_file(raw: bytes, filename: str) -> tuple[str, str]:
    """Schreibt Datei und liefert (absoluter Pfad, staging_token)."""
    ensure_staging_dir()
    _purge_expired_staging()
    token = uuid.uuid4().hex
    ext = Path(filename or "import.bin").suffix or ".bin"
    path = STAGING_DIR / f"{token}{ext}"
    path.write_bytes(raw)
    return str(path), token


def resolve_staging_token(token: str) -> str:
    """Token → absoluter Pfad; ValueError wenn ungültig oder abgelaufen."""
    if not _TOKEN_RE.fullmatch(token or ""):
        raise ValueError("Ungültiger Import-Token.")
    ensure_staging_dir()
    matches = [p for p in STAGING_DIR.glob(f"{token}*") if p.is_file()]
    if not matches:
        raise ValueError("Import-Datei abgelaufen — bitte Datei erneut hochladen.")
    path = matches[0]
    if time.time() - path.stat().st_mtime > STAGING_TTL_SEC:
        delete_staging_file(str(path))
        raise ValueError("Import-Datei abgelaufen — bitte Datei erneut hochladen.")
    return str(path)


def read_staging_file(path: str) -> bytes:
    return Path(path).read_bytes()


def delete_staging_file(path: str | None) -> None:
    if not path:
        return
    try:
        Path(path).unlink(missing_ok=True)
    except OSError:
        pass
