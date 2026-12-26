from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4
from fastapi import APIRouter, File, HTTPException, UploadFile

from app.models.schemas import (
    AddEvidenceRequest,
    AuditLogEntry,
    DocumentAnalysisResponse,
    EvidenceItem,
    InvestigationRun,
)
from app.repositories.json_store import JsonStore
from app.services.document_parser import save_and_analyze_upload
from app.services.investigator import run_investigation

router = APIRouter(prefix="/api/disputes", tags=["evidence"])


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


@router.post("/{dispute_id}/upload-evidence", response_model=DocumentAnalysisResponse)
async def upload_and_analyze_evidence(
    dispute_id: str,
    file: UploadFile = File(...),
) -> DocumentAnalysisResponse:
    store = JsonStore()
    if not store.get_dispute(dispute_id):
        raise HTTPException(status_code=404, detail=f"Dispute {dispute_id} not found")

    try:
        raw_bytes = await file.read()
        (
            upload_id,
            d_id,
            safe_name,
            stored_name,
            size_bytes,
            content_type,
            checksum,
            extracted,
        ) = save_and_analyze_upload(dispute_id, raw_bytes, file.filename or "evidence.pdf")

        # Check for duplicate checksum in attached evidence for this dispute
        existing_evidence = store.get_evidence(dispute_id)
        is_duplicate = any(
            e.structured_data.get("sha256_checksum") == checksum for e in existing_evidence
        )
        if is_duplicate:
            extracted.summary += " [Notice: Identical file checksum already attached to this dispute]"

        now = _utc_now()
        store.add_audit_log(
            AuditLogEntry(
                audit_id=f"AUD-{uuid4().hex[:8].upper()}",
                timestamp=now,
                dispute_id=dispute_id,
                event_type="EVIDENCE_UPLOADED",
                actor="System Upload Service",
                title=f"Evidence document uploaded: {safe_name}",
                detail=(
                    f"File: {safe_name} ({size_bytes} bytes, {content_type}) | "
                    f"SHA256: {checksum[:12]}... | Suggested: {extracted.suggested_evidence_type.value}"
                ),
                metadata={
                    "upload_id": upload_id,
                    "original_filename": safe_name,
                    "stored_filename": stored_name,
                    "file_size_bytes": size_bytes,
                    "content_type": content_type,
                    "sha256_checksum": checksum,
                    "suggested_type": extracted.suggested_evidence_type.value,
                    "confidence_score": extracted.confidence_score,
                },
            )
        )

        return DocumentAnalysisResponse(
            upload_id=upload_id,
            dispute_id=d_id,
            original_filename=safe_name,
            stored_filename=stored_name,
            file_size_bytes=size_bytes,
            content_type=content_type,
            sha256_checksum=checksum,
            uploaded_at=now,
            extracted_data=extracted,
            analyst_review_required=True,
        )

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Upload processing failed: {exc}")


@router.post("/{dispute_id}/evidence")
def add_evidence_and_reassess(
    dispute_id: str,
    payload: AddEvidenceRequest,
) -> dict[str, object]:
    store = JsonStore()
    if not store.get_dispute(dispute_id):
        raise HTTPException(status_code=404, detail=f"Dispute {dispute_id} not found")

    now = _utc_now()
    structured = dict(payload.structured_data)
    if (
        "[UNVERIFIED" in payload.title
        or "synthetic" in payload.title.lower()
        or "synthetic" in payload.summary.lower()
        or "fictional" in payload.source_name.lower()
        or payload.structured_data.get("is_synthetic")
    ):
        structured["is_synthetic"] = True
        structured["verification_status"] = "UNVERIFIED"

    if payload.upload_id:
        structured["upload_id"] = payload.upload_id
    if payload.original_filename:
        structured["original_filename"] = payload.original_filename
    if payload.sha256_checksum:
        structured["sha256_checksum"] = payload.sha256_checksum
    if payload.analyst_confirmed is not None:
        structured["analyst_confirmed"] = payload.analyst_confirmed
        structured["confirmed_at"] = now

    evidence = EvidenceItem(
        evidence_id=f"EVD-{uuid4().hex[:8].upper()}",
        dispute_id=dispute_id,
        evidence_type=payload.evidence_type,
        title=payload.title,
        source_name=payload.source_name,
        submitted_by=payload.submitted_by,
        submitted_at=now,
        summary=payload.summary,
        structured_data=structured,
        trust_level=payload.trust_level,
    )
    store.add_evidence(evidence)

    store.add_audit_log(
        AuditLogEntry(
            audit_id=f"AUD-{uuid4().hex[:8].upper()}",
            timestamp=now,
            dispute_id=dispute_id,
            event_type="EVIDENCE_CONFIRMED" if payload.analyst_confirmed else "EVIDENCE_ADDED",
            actor=payload.submitted_by,
            title=f"New evidence attached: {payload.title}",
            detail=f"Source: {payload.source_name} ({payload.evidence_type.value}). {payload.summary}",
            metadata={
                "evidence_id": evidence.evidence_id,
                "evidence_type": payload.evidence_type.value,
                "trust_level": payload.trust_level,
                "upload_id": payload.upload_id,
                "sha256_checksum": payload.sha256_checksum,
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
