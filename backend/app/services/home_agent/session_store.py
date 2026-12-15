"""In-Memory Agent-Sessions (pro Mandant, TTL)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, Optional


@dataclass
class AgentSession:
    id: str
    tenant_id: uuid.UUID
    task_id: str
    step_index: int
    slots: Dict[str, Any] = field(default_factory=dict)
    status: str = "active"
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    result: Optional[Dict[str, Any]] = None


_sessions: Dict[str, AgentSession] = {}
_TTL = timedelta(hours=4)


def _gc() -> None:
    cutoff = datetime.utcnow() - _TTL
    stale = [sid for sid, s in _sessions.items() if s.updated_at < cutoff]
    for sid in stale:
        _sessions.pop(sid, None)


def create_session(tenant_id: uuid.UUID, task_id: str) -> AgentSession:
    _gc()
    sid = str(uuid.uuid4())
    session = AgentSession(id=sid, tenant_id=tenant_id, task_id=task_id, step_index=0)
    _sessions[sid] = session
    return session


def get_session(session_id: str, tenant_id: uuid.UUID) -> Optional[AgentSession]:
    _gc()
    s = _sessions.get(session_id)
    if not s or s.tenant_id != tenant_id:
        return None
    return s


def cancel_session(session_id: str, tenant_id: uuid.UUID) -> bool:
    s = get_session(session_id, tenant_id)
    if not s:
        return False
    s.status = "cancelled"
    s.updated_at = datetime.utcnow()
    return True
