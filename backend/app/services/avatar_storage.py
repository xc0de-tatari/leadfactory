"""Profilbilder pro Mandant auf dem Dateisystem."""

from __future__ import annotations

import uuid
from pathlib import Path

UPLOAD_ROOT = Path(__file__).resolve().parents[2] / "uploads"
AVATAR_DIR = UPLOAD_ROOT / "avatars"
MAX_BYTES = 2 * 1024 * 1024
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}


def ensure_avatar_dir() -> None:
    AVATAR_DIR.mkdir(parents=True, exist_ok=True)


def avatar_relative_url(tenant_id: uuid.UUID, *, version: int | None = None) -> str:
    base = f"/uploads/avatars/{tenant_id}.jpg"
    if version:
        return f"{base}?v={version}"
    return base


def avatar_file_path(tenant_id: uuid.UUID) -> Path:
    return AVATAR_DIR / f"{tenant_id}.jpg"


def save_tenant_avatar(tenant_id: uuid.UUID, content: bytes, content_type: str) -> str:
    if content_type not in ALLOWED_TYPES:
        raise ValueError("Nur JPEG, PNG oder WebP erlaubt")
    if len(content) > MAX_BYTES:
        raise ValueError("Datei zu groß (max. 2 MB)")
    ensure_avatar_dir()
    path = avatar_file_path(tenant_id)
    if content_type in ("image/png", "image/webp"):
        try:
            from io import BytesIO

            from PIL import Image

            img = Image.open(BytesIO(content))
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            buf = BytesIO()
            img.save(buf, format="JPEG", quality=90)
            content = buf.getvalue()
        except ImportError:
            raise ValueError("PNG/WebP benötigt Pillow auf dem Server — bitte JPEG nutzen")
    path.write_bytes(content)
    import time

    return avatar_relative_url(tenant_id, version=int(time.time()))


def delete_tenant_avatar(tenant_id: uuid.UUID) -> None:
    path = avatar_file_path(tenant_id)
    if path.is_file():
        path.unlink()
