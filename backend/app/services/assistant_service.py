from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from app.ai.base import AssistantChatInput
from app.ai.gemini_provider import get_ai_provider
from app.config import get_settings
from app.models.schemas import (
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantMessage,
    AuditLogEntry,
    ProviderTelemetry,
)
from app.repositories.json_store import JsonStore
from app.services.citations import dedupe_citations, make_citation
from app.services.confidence_scorer import compute_decision_and_confidence
from app.services.conflict_detector import detect_conflicts
from app.services.data_collector import collect_case_bundle
from app.services.fraud_intelligence_service import FraudIntelligenceService
from app.services.pattern_detector import detect_suspicious_patterns
from app.services.promo_verifier import verify_promo_conditions


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def ask_case_assistant(
    store: JsonStore,
    dispute_id: str,
    request: AssistantChatRequest,
    *,
    force_local_ai: bool = False,
) -> AssistantChatResponse:
    bundle = collect_case_bundle(store, dispute_id)
    if not bundle:
        raise KeyError(f"Dispute {dispute_id} not found")

    investigations = store.get_investigations(dispute_id)
    latest_run = investigations[-1] if investigations else None

    promo_result = verify_promo_conditions(bundle)
    conflicts = detect_conflicts(bundle, promo_result)
    patterns = detect_suspicious_patterns(bundle, promo_result)
    scoring = compute_decision_and_confidence(bundle, promo_result, conflicts, patterns)

    fraud_svc = FraudIntelligenceService(store)
    related_info = fraud_svc.get_related_for_dispute(dispute_id)
    fraud_signals = related_info.signals
    related_ids = related_info.related_dispute_ids

    signal_cits = [c for s in fraud_signals for c in s.citations]
    ev_cits = [
        make_citation(
            "SUPPLEMENTAL_EVIDENCE",
            ev.evidence_id,
            "structured_data",
            f"{ev.title} ({ev.source_name}, Trust: {ev.trust_level})",
            ev.trust_level,
        )
        for ev in bundle.evidence
    ]

    if latest_run:
        recommendation = latest_run.recommendation
        recommended_amount = latest_run.recommended_amount
        confidence_score = latest_run.confidence_score
        risk_score = latest_run.risk_score
        recommendation_citations = dedupe_citations(latest_run.recommendation_citations + signal_cits + ev_cits)
    else:
        recommendation = scoring.recommendation
        recommended_amount = scoring.recommended_amount
        confidence_score = scoring.confidence_score
        risk_score = scoring.risk_score
        recommendation_citations = dedupe_citations(
            [c for cf in conflicts for c in cf.citations]
            + [c for pat in patterns for c in pat.citations]
            + [c for rc in promo_result.rule_checks for c in rc.citations]
            + [c for fac in scoring.factors for c in fac.citations]
            + signal_cits
            + ev_cits
        )

    chat_input = AssistantChatInput(
        dispute=bundle.dispute,
        customer=bundle.customer,
        transaction=bundle.transaction,
        receipt=bundle.receipt,
        merchant_log=bundle.merchant_log,
        promo_offer=bundle.promo_offer,
        secondary_promo_offer=bundle.secondary_promo_offer,
        recommendation=recommendation,
        recommended_amount=recommended_amount,
        confidence_score=confidence_score,
        risk_score=risk_score,
        promo_result=promo_result,
        conflicts=conflicts,
        patterns=patterns,
        evidence=bundle.evidence,
        allowed_citations=recommendation_citations,
        messages=request.messages,
        question=request.question,
        fraud_signals=[s.model_dump() for s in fraud_signals],
        related_dispute_ids=related_ids,
    )

    settings = get_settings()
    ai_provider = get_ai_provider(settings=settings, force_local=force_local_ai)
    output = ai_provider.chat_assistant(chat_input)

    telemetry = ProviderTelemetry(
        provider_mode=output.provider_mode,
        provider_name=ai_provider.name,
        model_name=output.model_name,
        project_id=output.project_id,
        location=output.location,
        fallback_used=output.fallback_used,
        fallback_reason=output.fallback_reason,
        latency_ms=output.latency_ms,
        validated_citation_count=len(output.citations),
    )

    now = _utc_now()
    audit_entry = AuditLogEntry(
        audit_id=f"AUD-{dispute_id[-4:]}-{uuid4().hex[:6].upper()}",
        timestamp=now,
        dispute_id=dispute_id,
        event_type="ASSISTANT_QUERY",
        actor=request.analyst_id or "Alex Rivera (Analyst)",
        title="AI Analyst Copilot Queried",
        detail=f"Question: '{request.question[:80]}' | Mode: {output.provider_mode} ({output.latency_ms or 0}ms)",
        metadata={
            "question": request.question,
            "provider_mode": output.provider_mode,
            "fallback_used": output.fallback_used,
            "citations_cited": len(output.citations),
            "latency_ms": output.latency_ms,
        },
    )
    store.add_audit_log(audit_entry)

    return AssistantChatResponse(
        dispute_id=dispute_id,
        reply=output.reply,
        citations=output.citations,
        suggested_followups=output.suggested_followups,
        provider_telemetry=telemetry,
        human_approval_required=True,
    )
