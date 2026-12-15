"""Enterprise API-Fehler — konsistente JSON-Antworten."""

from __future__ import annotations

from typing import Any, Optional


class AppError(Exception):
    def __init__(
        self,
        message: str,
        *,
        code: str = "app_error",
        status_code: int = 400,
        details: Optional[dict[str, Any]] = None,
    ):
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}
        super().__init__(message)


class NotFoundError(AppError):
    def __init__(self, message: str = "Nicht gefunden", **kwargs):
        super().__init__(message, code=kwargs.pop("code", "not_found"), status_code=404, **kwargs)


class ForbiddenError(AppError):
    def __init__(self, message: str = "Keine Berechtigung", **kwargs):
        super().__init__(message, code=kwargs.pop("code", "forbidden"), status_code=403, **kwargs)


class ConflictError(AppError):
    def __init__(self, message: str = "Konflikt", **kwargs):
        super().__init__(message, code=kwargs.pop("code", "conflict"), status_code=409, **kwargs)


def error_payload(
    *,
    code: str,
    message: str,
    request_id: Optional[str] = None,
    details: Optional[dict] = None,
) -> dict:
    body: dict = {"error": True, "code": code, "message": message}
    if request_id:
        body["request_id"] = request_id
    if details:
        body["details"] = details
    return body
