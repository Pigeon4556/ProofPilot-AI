from __future__ import annotations

from fastapi import APIRouter, Query

from app.models.schemas import AuditLogEntry
from app.repositories.json_store import JsonStore

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("", response_model=list[AuditLogEntry])
def list_audit_logs(
    dispute_id: str | None = Query(default=None),
    event_type: str | None = Query(default=None),
) -> list[AuditLogEntry]:
    store = JsonStore()
    entries = store.get_audit_logs(dispute_id)
    if event_type:
        entries = [e for e in entries if e.event_type == event_type]
    return entries
