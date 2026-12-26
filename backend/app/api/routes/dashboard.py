from __future__ import annotations

from collections import Counter
from fastapi import APIRouter

from app.ai.gemini_provider import is_vertex_provider_selected
from app.config import get_settings
from app.models.schemas import DashboardSummaryResponse, DisputeStatus
from app.repositories.json_store import JsonStore

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardSummaryResponse)
def get_dashboard_summary() -> DashboardSummaryResponse:
    store = JsonStore()
    settings = get_settings()
    disputes = store.get_disputes()
    audit_logs = store.get_audit_logs()

    total = len(disputes)
    pending_approval = sum(1 for d in disputes if d.status == DisputeStatus.PENDING_APPROVAL)
    total_claimed = round(sum(d.claimed_amount for d in disputes), 2)
    total_recommended = round(sum(d.latest_recommended_amount for d in disputes), 2)
    prevented_payout = round(max(0.0, total_claimed - total_recommended), 2)
    avg_confidence = round(sum(d.latest_confidence for d in disputes) / total) if total else 0
    total_conflicts = sum(d.conflict_count for d in disputes)
    total_patterns = sum(d.pattern_count for d in disputes)
    reassessments = sum(1 for a in audit_logs if a.event_type == "REASSESSMENT_TRIGGERED")

    status_counts = Counter(d.status.value for d in disputes)
    rec_counts = Counter(d.latest_recommendation.value for d in disputes if d.latest_recommendation)
    type_counts = Counter(d.dispute_type.value for d in disputes)

    confidence_buckets = {
        "Low (<60%)": sum(1 for d in disputes if d.latest_confidence < 60),
        "Moderate (60-79%)": sum(1 for d in disputes if 60 <= d.latest_confidence < 80),
        "High (80%+)": sum(1 for d in disputes if d.latest_confidence >= 80),
    }

    priority_rank = {"URGENT": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    priority_queue = sorted(
        disputes,
        key=lambda d: (
            0 if d.status == DisputeStatus.PENDING_APPROVAL else 1,
            priority_rank.get(d.priority, 4),
            -d.latest_risk_score,
        ),
    )

    return DashboardSummaryResponse(
        kpis={
            "total_disputes": total,
            "pending_approval": pending_approval,
            "avg_confidence": avg_confidence,
            "total_conflicts": total_conflicts,
            "suspicious_signals": total_patterns,
            "total_claimed_amount": total_claimed,
            "recommended_payout_total": total_recommended,
            "prevented_exposure": prevented_payout,
            "reassessments_completed": reassessments,
            "independent_sources": len(store.get_source_inventory()),
        },
        status_breakdown=[{"name": k, "value": v} for k, v in status_counts.items()],
        recommendation_breakdown=[{"name": k, "value": v} for k, v in rec_counts.items()],
        dispute_type_breakdown=[{"name": k, "value": v} for k, v in type_counts.items()],
        confidence_distribution=[{"bucket": k, "count": v} for k, v in confidence_buckets.items()],
        priority_queue=priority_queue,
        recent_activity=audit_logs[:12],
        ai_provider_status={
            "configured_provider": settings.ai_provider,
            "active_provider": (
                f"vertex-gemini:{settings.gemini_model}"
                if is_vertex_provider_selected(settings.ai_provider)
                else "local-deterministic-v1"
            ),
            "mode": (
                "VERTEX_GEMINI"
                if is_vertex_provider_selected(settings.ai_provider)
                else "LOCAL"
            ),
            "project_id": settings.google_cloud_project or None,
            "location": settings.google_cloud_location or None,
            "model_name": settings.gemini_model,
            "auth_method": "ADC" if is_vertex_provider_selected(settings.ai_provider) else "NONE_OFFLINE",
            "fallback_to_local": settings.ai_fallback_to_local,
            "vertex_enable_on_seed": settings.vertex_enable_on_seed,
            "vertex_configured": bool(settings.google_cloud_project and settings.google_cloud_location),
        },
    )
