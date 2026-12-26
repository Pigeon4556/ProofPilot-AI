from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.models.schemas import (
    FraudIntelligenceOverviewResponse,
    FraudSignal,
    FraudSignalType,
    RelatedDisputesResponse,
    Severity,
    SignalReviewStatus,
    UpdateSignalStatusRequest,
)
from app.repositories.json_store import JsonStore
from app.services.fraud_intelligence_service import FraudIntelligenceService

router = APIRouter(prefix="/api/fraud-intelligence", tags=["fraud-intelligence"])


@router.get("/overview", response_model=FraudIntelligenceOverviewResponse)
def get_fraud_intelligence_overview() -> FraudIntelligenceOverviewResponse:
    """Return high-level summary KPIs and all detected cross-dispute fraud signals."""
    store = JsonStore()
    service = FraudIntelligenceService(store)
    return service.get_overview()


@router.get("/signals", response_model=list[FraudSignal])
def list_fraud_signals(
    signal_type: FraudSignalType | None = Query(default=None, description="Filter by signal type"),
    severity: Severity | None = Query(default=None, description="Filter by severity level"),
    dispute_id: str | None = Query(default=None, description="Filter by affected dispute ID"),
    review_status: SignalReviewStatus | None = Query(default=None, description="Filter by review status"),
) -> list[FraudSignal]:
    """Return filtered list of detected cross-dispute fraud signals."""
    store = JsonStore()
    service = FraudIntelligenceService(store)
    signals = service.detect_signals()

    if signal_type:
        signals = [s for s in signals if s.signal_type == signal_type]
    if severity:
        signals = [s for s in signals if s.severity == severity]
    if dispute_id:
        d_id = dispute_id.strip().upper()
        signals = [s for s in signals if d_id in (x.upper() for x in s.affected_dispute_ids)]
    if review_status:
        signals = [s for s in signals if s.review_status == review_status]

    return signals


@router.get("/disputes/{dispute_id}/related", response_model=RelatedDisputesResponse)
def get_related_disputes_for_case(dispute_id: str) -> RelatedDisputesResponse:
    """Return fraud signals and related disputes linked to a specific case."""
    store = JsonStore()
    if not store.get_dispute(dispute_id):
        raise HTTPException(status_code=404, detail=f"Dispute {dispute_id} not found")
    try:
        service = FraudIntelligenceService(store)
        return service.get_related_for_dispute(dispute_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Dispute {dispute_id} not found")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve related disputes: {exc}")


@router.patch("/signals/{signal_id}/status", response_model=FraudSignal)
def update_signal_status(signal_id: str, payload: UpdateSignalStatusRequest) -> FraudSignal:
    """Update analyst review status and notes for a specific fraud signal."""
    store = JsonStore()
    service = FraudIntelligenceService(store)
    try:
        return service.update_signal_review_status(
            signal_id=signal_id,
            status=payload.review_status,
            notes=payload.reviewer_notes,
        )
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Fraud signal {signal_id} not found")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to update signal status: {exc}")
