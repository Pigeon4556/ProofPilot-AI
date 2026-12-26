from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4
from fastapi import APIRouter

from app.config import get_settings
from app.models.schemas import AuditLogEntry
from app.repositories.json_store import JsonStore
from app.services.investigator import ensure_initial_investigations

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health_check() -> dict[str, str]:
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "tagline": settings.app_tagline,
        "env": settings.app_env,
        "ai_provider": settings.ai_provider,
    }


@router.get("/sources")
def get_data_sources() -> dict[str, object]:
    store = JsonStore()
    return {
        "sources": store.get_source_inventory(),
        "promo_offers": [p.model_dump(mode="json") for p in store.get_promo_offers()],
        "transactions": [t.model_dump(mode="json") for t in store.get_transactions()],
        "receipts": [r.model_dump(mode="json") for r in store.get_receipts()],
        "customer_profiles": [c.model_dump(mode="json") for c in store.get_customer_profiles()],
        "merchant_logs": [m.model_dump(mode="json") for m in store.get_merchant_logs()],
    }


@router.post("/system/reset")
def reset_demo_state() -> dict[str, object]:
    store = JsonStore()
    store.reset_state()
    ensure_initial_investigations(store)
    store.add_audit_log(
        AuditLogEntry(
            audit_id=f"AUD-{uuid4().hex[:8].upper()}",
            timestamp=datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            event_type="SYSTEM_RESET",
            actor="Demo Operator",
            title="Demo workspace reset to clean seed state",
            detail="All runtime evidence, reassessments, and approvals were cleared and v1 investigations re-seeded.",
        )
    )
    return {"status": "reset_complete", "disputes": len(store.get_disputes())}
