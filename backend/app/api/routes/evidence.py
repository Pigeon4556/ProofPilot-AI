from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4
from fastapi import APIRouter, HTTPException

from app.models.schemas import (
    AddEvidenceRequest,
    AuditLogEntry,
    EvidenceItem,
    InvestigationRun,
)
from app.repositories.json_store import JsonStore
from app.services.investigator import run_investigation

router = APIRouter(prefix="/api/disputes", tags=["evidence"])


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


@router.post("/{dispute_id}/evidence")
def add_evidence_and_reassess(
    dispute_id: str,
    payload: AddEvidenceRequest,
) -> dict[str, object]:
    store = JsonStore()
    if not store.get_dispute(dispute_id):
        raise HTTPException(status_code=404, detail=f"Dispute {dispute_id} not found")

    now = _utc_now()
    evidence = EvidenceItem(
        evidence_id=f"EVD-{uuid4().hex[:8].upper()}",
        dispute_id=dispute_id,
        evidence_type=payload.evidence_type,
        title=payload.title,
        source_name=payload.source_name,
        submitted_by=payload.submitted_by,
        submitted_at=now,
        summary=payload.summary,
        structured_data=payload.structured_data,
        trust_level=payload.trust_level,
    )
    store.add_evidence(evidence)

    store.add_audit_log(
        AuditLogEntry(
            audit_id=f"AUD-{uuid4().hex[:8].upper()}",
            timestamp=now,
            dispute_id=dispute_id,
            event_type="EVIDENCE_ADDED",
            actor=payload.submitted_by,
            title=f"New evidence attached: {payload.title}",
            detail=f"Source: {payload.source_name} ({payload.evidence_type.value}). {payload.summary}",
            metadata={
                "evidence_id": evidence.evidence_id,
                "evidence_type": payload.evidence_type.value,
                "trust_level": payload.trust_level,
            },
        )
    )

    reassessment: InvestigationRun | None = None
    if payload.auto_reinvestigate:
        reassessment = run_investigation(
            store,
            dispute_id,
            triggered_by=f"New Evidence: {payload.title}",
        )

    return {
        "evidence": evidence.model_dump(mode="json"),
        "investigation": reassessment.model_dump(mode="json") if reassessment else None,
    }
