from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Response

from app.models.schemas import (
    DisputeDetailResponse,
    DisputeRecord,
    DisputeStatus,
    DisputeTimelineResponse,
    DisputeType,
    InvestigationRun,
    VersionComparisonResponse,
)
from app.repositories.json_store import JsonStore
from app.services.data_collector import collect_case_bundle
from app.services.investigator import run_investigation
from app.services.pdf_report_service import PdfReportService
from app.services.timeline_service import (
    build_dispute_timeline,
    compare_investigation_versions,
)

router = APIRouter(prefix="/api/disputes", tags=["disputes"])


@router.get("", response_model=list[DisputeRecord])
def list_disputes(
    status: DisputeStatus | None = Query(default=None),
    dispute_type: DisputeType | None = Query(default=None),
    search: str | None = Query(default=None),
) -> list[DisputeRecord]:
    store = JsonStore()
    items = store.get_disputes()
    if status:
        items = [d for d in items if d.status == status]
    if dispute_type:
        items = [d for d in items if d.dispute_type == dispute_type]
    if search:
        q = search.strip().lower()
        items = [
            d
            for d in items
            if q in d.dispute_id.lower()
            or q in d.title.lower()
            or q in d.customer_name.lower()
            or q in d.merchant_name.lower()
            or q in (d.claimed_promo_code or "").lower()
        ]
    return items


@router.get("/{dispute_id}", response_model=DisputeDetailResponse)
def get_dispute_detail(dispute_id: str) -> DisputeDetailResponse:
    store = JsonStore()
    bundle = collect_case_bundle(store, dispute_id)
    if not bundle:
        raise HTTPException(status_code=404, detail=f"Dispute {dispute_id} not found")

    investigations = store.get_investigations(dispute_id)
    approvals = store.get_approvals(dispute_id)
    audit_events = store.get_audit_logs(dispute_id)
    templates = store.get_evidence_templates(dispute_id)

    return DisputeDetailResponse(
        dispute=bundle.dispute,
        customer=bundle.customer,
        transaction=bundle.transaction,
        receipt=bundle.receipt,
        promo_offer=bundle.promo_offer,
        secondary_promo_offer=bundle.secondary_promo_offer,
        merchant_log=bundle.merchant_log,
        evidence=bundle.evidence,
        investigations=investigations,
        latest_investigation=investigations[-1] if investigations else None,
        approvals=approvals,
        audit_events=audit_events,
        evidence_templates=templates,
    )


@router.post("/{dispute_id}/investigate", response_model=InvestigationRun)
def trigger_investigation(dispute_id: str) -> InvestigationRun:
    store = JsonStore()
    if not store.get_dispute(dispute_id):
        raise HTTPException(status_code=404, detail=f"Dispute {dispute_id} not found")
    return run_investigation(store, dispute_id, triggered_by="Manual Analyst Re-Investigation")


@router.get("/{dispute_id}/timeline", response_model=DisputeTimelineResponse)
def get_dispute_timeline(dispute_id: str) -> DisputeTimelineResponse:
    store = JsonStore()
    if not store.get_dispute(dispute_id):
        raise HTTPException(status_code=404, detail=f"Dispute {dispute_id} not found")
    try:
        return build_dispute_timeline(store, dispute_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Dispute {dispute_id} not found")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to generate timeline: {exc}")


@router.get("/{dispute_id}/investigations/compare", response_model=VersionComparisonResponse)
def compare_versions(
    dispute_id: str,
    v1: int = Query(..., ge=1, description="Baseline investigation version"),
    v2: int = Query(..., ge=1, description="Comparison investigation version"),
) -> VersionComparisonResponse:
    store = JsonStore()
    if not store.get_dispute(dispute_id):
        raise HTTPException(status_code=404, detail=f"Dispute {dispute_id} not found")
    try:
        return compare_investigation_versions(store, dispute_id, v1, v2)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Dispute {dispute_id} not found")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to compare versions: {exc}")


@router.get("/{dispute_id}/report/pdf")
def export_investigation_pdf(dispute_id: str) -> Response:
    store = JsonStore()
    if not store.get_dispute(dispute_id):
        raise HTTPException(status_code=404, detail=f"Dispute {dispute_id} not found")
    try:
        service = PdfReportService(store)
        pdf_bytes = service.generate_report(dispute_id)
        filename = f"proofpilot_investigation_{dispute_id}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Cache-Control": "no-cache, no-store, must-revalidate",
            },
        )
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Dispute {dispute_id} not found")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to generate PDF report: {exc}")


