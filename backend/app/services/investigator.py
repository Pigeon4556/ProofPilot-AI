from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from app.ai.gemini_provider import get_ai_provider
from app.ai.base import SynthesisInput
from app.config import get_settings
from app.models.schemas import (
    AuditLogEntry,
    ConflictFinding,
    DisputeStatus,
    EvidenceType,
    InvestigationDiff,
    InvestigationRun,
    ProviderTelemetry,
    SourceSnapshot,
    SuspiciousPattern,
)
from app.repositories.json_store import JsonStore
from app.services.citations import dedupe_citations
from app.services.confidence_scorer import compute_decision_and_confidence
from app.services.conflict_detector import detect_conflicts
from app.services.data_collector import CaseBundle, collect_case_bundle
from app.services.pattern_detector import detect_suspicious_patterns
from app.services.promo_verifier import verify_promo_conditions


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _build_source_snapshots(
    bundle: CaseBundle,
    conflicts: list[ConflictFinding],
    patterns: list[SuspiciousPattern],
) -> list[SourceSnapshot]:
    txn = bundle.transaction
    rcp = bundle.receipt
    log = bundle.merchant_log
    cust = bundle.customer
    promo = bundle.promo_offer

    has_bill_conflict = any(c.code == "BILL_VS_CHARGE_MISMATCH" for c in conflicts)
    has_tamper = any(c.code == "SUBMITTED_INVOICE_MISMATCH" for c in conflicts)
    has_auth = any(c.code == "DUPLICATE_AUTH_PENDING" for c in conflicts)
    has_promo_fail = any(c.code == "PROMO_TERM_VIOLATION" for c in conflicts)
    has_inr_wait = any(c.code == "MISSING_DELIVERY_CONFIRMATION" for c in conflicts)
    has_inr_pod = any(c.code == "DELIVERY_VS_INR_CONFLICT" for c in conflicts)
    has_high_cust = cust.risk_tier == "HIGH" or any(p.code == "HIGH_DISPUTE_VELOCITY" for p in patterns)

    snapshots = [
        SourceSnapshot(
            source_key="payment_ledger",
            source_label="Payment Ledger",
            status="CONFLICT" if (has_bill_conflict or has_auth) else "VERIFIED",
            last_updated=txn.entries[0].timestamp if txn.entries else bundle.dispute.opened_at,
            summary=(
                f"Settled ${txn.settled_total:,.2f} | Pending auth ${txn.pending_auth_total:,.2f} "
                f"| Captured promo: {txn.captured_promo_code or 'None'}"
            ),
            key_fields={
                "Transaction ID": txn.transaction_id,
                "Entries": str(len(txn.entries)),
                "Method": txn.payment_method,
                "Settled Total": f"${txn.settled_total:,.2f}",
                "Pending Auth": f"${txn.pending_auth_total:,.2f}",
            },
            record_ids=[txn.transaction_id] + [e.entry_id for e in txn.entries],
            raw_record=txn.model_dump(mode="json"),
        ),
        SourceSnapshot(
            source_key="receipt_bill",
            source_label="Receipt & Invoice",
            status="FLAGGED" if has_tamper else ("CONFLICT" if has_bill_conflict else "VERIFIED"),
            last_updated=rcp.issued_at,
            summary=(
                f"Canonical total ${rcp.canonical_total:,.2f}"
                + (
                    f" vs uploaded ${rcp.customer_submitted_total:,.2f}"
                    if rcp.customer_submitted_total and rcp.customer_submitted_total != rcp.canonical_total
                    else ""
                )
            ),
            key_fields={
                "Receipt ID": rcp.receipt_id,
                "Subtotal": f"${rcp.subtotal:,.2f}",
                "Promo Shown": f"{rcp.promo_code_shown or 'None'} (-${rcp.promo_discount_shown:,.2f})",
                "Hash Verified": "Yes" if rcp.document_metadata.get("hash_verified", True) else "FAILED",
            },
            record_ids=[rcp.receipt_id],
            raw_record=rcp.model_dump(mode="json"),
        ),
        SourceSnapshot(
            source_key="promo_catalog",
            source_label="Promo Rules Catalog",
            status="CONFLICT" if has_promo_fail else "VERIFIED",
            last_updated=promo.valid_from if promo else bundle.dispute.opened_at,
            summary=(
                f"{promo.promo_code}: {promo.description}"
                if promo
                else "No promotional offer associated with order."
            ),
            key_fields={
                "Offer Code": promo.promo_code if promo else "N/A",
                "Min Spend": f"${promo.min_spend:,.2f}" if promo else "N/A",
                "Stackable": ("Yes" if promo.stackable else "No") if promo else "N/A",
                "Status": ("Active" if promo.active else "Expired") if promo else "N/A",
            },
            record_ids=[
                code
                for code in [
                    promo.promo_code if promo else None,
                    bundle.secondary_promo_offer.promo_code if bundle.secondary_promo_offer else None,
                ]
                if code
            ],
            raw_record=(
                {
                    "primary_promo": promo.model_dump(mode="json") if promo else None,
                    "secondary_promo": bundle.secondary_promo_offer.model_dump(mode="json")
                    if bundle.secondary_promo_offer
                    else None,
                }
                if (promo or bundle.secondary_promo_offer)
                else None
            ),
        ),
        SourceSnapshot(
            source_key="merchant_log",
            source_label="Merchant & Carrier Log",
            status="CONFLICT" if has_inr_pod else ("INCONCLUSIVE" if has_inr_wait else "VERIFIED"),
            last_updated=log.last_scan_at or log.order_placed_at,
            summary=f"POS ${log.pos_recorded_total:,.2f} | Fulfillment: {log.fulfillment_status} | Delivery: {log.delivery_status or 'N/A'}",
            key_fields={
                "Log ID": log.log_id,
                "POS Total": f"${log.pos_recorded_total:,.2f}",
                "Carrier": f"{log.carrier or 'N/A'} ({log.tracking_number or '—'})",
                "Signature": "Captured" if log.signature_captured else "None",
            },
            record_ids=[log.log_id],
            raw_record=log.model_dump(mode="json"),
        ),
        SourceSnapshot(
            source_key="customer_profile",
            source_label="Customer History & Risk",
            status="FLAGGED" if has_high_cust else "VERIFIED",
            last_updated=bundle.dispute.opened_at,
            summary=f"{cust.total_orders} orders, ${cust.lifetime_spend:,.2f} LTV, {cust.prior_disputes_count} prior dispute(s)",
            key_fields={
                "Customer ID": cust.customer_id,
                "Email": cust.email,
                "Risk Tier": cust.risk_tier,
                "Disputes (60d)": str(cust.disputes_last_60_days),
                "Flags": ", ".join(cust.account_flags) if cust.account_flags else "None",
            },
            record_ids=[cust.customer_id],
            raw_record=cust.model_dump(mode="json"),
        ),
    ]

    if bundle.evidence:
        latest = bundle.evidence[-1]
        all_ev_ids = [e.evidence_id for e in bundle.evidence]
        has_loss = any(e.evidence_type == EvidenceType.CARRIER_LOSS_NOTICE for e in bundle.evidence)
        has_pod = any(e.evidence_type == EvidenceType.DELIVERY_PROOF for e in bundle.evidence)
        has_fraud = any(e.evidence_type == EvidenceType.FRAUD_INTEL_REPORT for e in bundle.evidence)
        snapshots.append(
            SourceSnapshot(
                source_key="supplemental_evidence",
                source_label="Supplemental Evidence",
                status="FLAGGED" if has_fraud else ("CONFLICT" if has_pod else "VERIFIED"),
                last_updated=latest.submitted_at,
                summary=f"{len(bundle.evidence)} artifact(s) attached: {', '.join(all_ev_ids)}",
                key_fields={
                    "Evidence IDs": ", ".join(all_ev_ids),
                    "Count": str(len(bundle.evidence)),
                    "Latest Source": latest.source_name,
                    "Latest Trust": latest.trust_level,
                    "Latest Type": "LOSS_NOTICE" if has_loss and latest.evidence_type == EvidenceType.CARRIER_LOSS_NOTICE else latest.evidence_type.value,
                },
                record_ids=all_ev_ids,
                raw_record=[e.model_dump(mode="json") for e in bundle.evidence],
            )
        )

    return snapshots


def _build_diff(
    previous: InvestigationRun,
    new_rec: str,
    new_amount: float,
    new_conf: int,
    new_conflicts: list[ConflictFinding],
    new_patterns: list[SuspiciousPattern],
    new_version: int,
    triggered_by: str,
) -> InvestigationDiff:
    prev_conflict_titles = {c.title for c in previous.conflicts}
    next_conflict_titles = {c.title for c in new_conflicts}
    prev_pattern_titles = {p.title for p in previous.suspicious_patterns}
    next_pattern_titles = {p.title for p in new_patterns}

    conf_delta = new_conf - previous.confidence_score
    amt_delta = round(new_amount - previous.recommended_amount, 2)
    rec_changed = previous.recommendation.value != new_rec

    parts: list[str] = []
    if rec_changed:
        parts.append(f"Recommendation shifted from {previous.recommendation.value} to {new_rec}")
    else:
        parts.append(f"Recommendation held at {new_rec}")
    parts.append(f"confidence moved {previous.confidence_score}% → {new_conf}% ({conf_delta:+d} pts)")
    if amt_delta != 0:
        parts.append(f"payout changed ${previous.recommended_amount:,.2f} → ${new_amount:,.2f}")

    return InvestigationDiff(
        previous_version=previous.version,
        new_version=new_version,
        triggered_by=triggered_by,
        previous_recommendation=previous.recommendation,
        new_recommendation=new_rec,  # type: ignore[arg-type]
        recommendation_changed=rec_changed,
        previous_confidence=previous.confidence_score,
        new_confidence=new_conf,
        confidence_delta=conf_delta,
        previous_amount=previous.recommended_amount,
        new_amount=new_amount,
        amount_delta=amt_delta,
        resolved_conflicts=sorted(prev_conflict_titles - next_conflict_titles),
        new_conflicts=sorted(next_conflict_titles - prev_conflict_titles),
        resolved_patterns=sorted(prev_pattern_titles - next_pattern_titles),
        new_patterns=sorted(next_pattern_titles - prev_pattern_titles),
        summary="; ".join(parts) + ".",
    )


def run_investigation(
    store: JsonStore,
    dispute_id: str,
    triggered_by: str = "Initial Automated Investigation",
    event_type: str = "INVESTIGATION_RUN",
    *,
    force_local_ai: bool = False,
) -> InvestigationRun:
    bundle = collect_case_bundle(store, dispute_id)
    if not bundle:
        raise KeyError(f"Dispute {dispute_id} not found")

    previous_runs = store.get_investigations(dispute_id)
    previous_run = previous_runs[-1] if previous_runs else None
    new_version = (previous_run.version + 1) if previous_run else 1

    # Step 1: Verify promotional offer rules & bill math
    promo_result = verify_promo_conditions(bundle)

    # Step 2: Cross-source conflict detection
    conflicts = detect_conflicts(bundle, promo_result)

    # Step 3: Suspicious pattern & fraud signal detection
    patterns = detect_suspicious_patterns(bundle, promo_result)

    # Step 4: Recommendation & transparent confidence scoring
    scoring = compute_decision_and_confidence(bundle, promo_result, conflicts, patterns)

    # Step 5: Build independent source snapshots & authoritative Phase 1 citation allowlist
    snapshots = _build_source_snapshots(bundle, conflicts, patterns)
    recommendation_citations = dedupe_citations(
        [c for cf in conflicts for c in cf.citations]
        + [c for pat in patterns for c in pat.citations]
        + [c for rc in promo_result.rule_checks for c in rc.citations]
        + [c for fac in scoring.factors for c in fac.citations]
    )

    # Step 6: Pluggable AI synthesis (LocalDeterministicProvider default; VertexGeminiProvider via ADC)
    settings = get_settings()
    ai_provider = get_ai_provider(settings=settings, force_local=force_local_ai)
    synthesis = ai_provider.synthesize(
        SynthesisInput(
            dispute=bundle.dispute,
            customer=bundle.customer,
            transaction=bundle.transaction,
            receipt=bundle.receipt,
            merchant_log=bundle.merchant_log,
            promo_offer=bundle.promo_offer,
            secondary_promo_offer=bundle.secondary_promo_offer,
            recommendation=scoring.recommendation,
            recommended_amount=scoring.recommended_amount,
            confidence_score=scoring.confidence_score,
            risk_score=scoring.risk_score,
            promo_result=promo_result,
            conflicts=conflicts,
            patterns=patterns,
            evidence=bundle.evidence,
            allowed_citations=recommendation_citations,
            version=new_version,
        )
    )

    telemetry = ProviderTelemetry(
        provider_mode=synthesis.provider_mode,
        provider_name=synthesis.provider_name,
        model_name=synthesis.model_name,
        project_id=synthesis.project_id,
        location=synthesis.location,
        fallback_used=synthesis.fallback_used,
        fallback_reason=synthesis.fallback_reason,
        latency_ms=synthesis.latency_ms,
        validated_citation_count=len(synthesis.cited_highlights),
    )

    diff = (
        _build_diff(
            previous=previous_run,
            new_rec=scoring.recommendation.value,
            new_amount=scoring.recommended_amount,
            new_conf=scoring.confidence_score,
            new_conflicts=conflicts,
            new_patterns=patterns,
            new_version=new_version,
            triggered_by=triggered_by,
        )
        if previous_run
        else None
    )

    now = _utc_now()
    run = InvestigationRun(
        run_id=f"RUN-{dispute_id[-4:]}-V{new_version}-{uuid4().hex[:4].upper()}",
        dispute_id=dispute_id,
        version=new_version,
        created_at=now,
        triggered_by=triggered_by,
        provider=synthesis.provider_name,
        provider_telemetry=telemetry,
        recommendation=scoring.recommendation,
        recommended_amount=scoring.recommended_amount,
        confidence_score=scoring.confidence_score,
        confidence_label=scoring.confidence_label,  # type: ignore[arg-type]
        risk_score=scoring.risk_score,
        executive_summary=synthesis.executive_summary,
        rationale_points=synthesis.rationale_points,
        confidence_factors=scoring.factors,
        promo_verification=promo_result,
        conflicts=conflicts,
        suspicious_patterns=patterns,
        source_snapshots=snapshots,
        evidence_ids_used=[e.evidence_id for e in bundle.evidence],
        recommendation_citations=recommendation_citations,
        diff_from_previous=diff,
    )

    store.add_investigation(run)

    # Update dispute summary — always routes through human approval gate!
    dispute = bundle.dispute
    dispute.latest_version = new_version
    dispute.latest_recommendation = scoring.recommendation
    dispute.latest_recommended_amount = scoring.recommended_amount
    dispute.latest_confidence = scoring.confidence_score
    dispute.latest_risk_score = scoring.risk_score
    dispute.conflict_count = len(conflicts)
    dispute.pattern_count = len(patterns)
    dispute.updated_at = now
    dispute.status = DisputeStatus.PENDING_APPROVAL
    dispute.final_decision = None  # Reassessment reopens HITL gate
    store.save_dispute(dispute)

    # Record immutable audit entry
    store.add_audit_log(
        AuditLogEntry(
            audit_id=f"AUD-{uuid4().hex[:8].upper()}",
            timestamp=now,
            dispute_id=dispute_id,
            event_type="REASSESSMENT_TRIGGERED" if previous_run else "INVESTIGATION_RUN",
            actor=f"ProofPilot Agent ({synthesis.provider_name})",
            title=(
                f"Reassessed {dispute_id} → v{new_version}: {scoring.recommendation.value}"
                if previous_run
                else f"Investigated {dispute_id} (v1): {scoring.recommendation.value}"
            ),
            detail=diff.summary if diff else synthesis.executive_summary,
            metadata={
                "version": new_version,
                "recommendation": scoring.recommendation.value,
                "confidence_score": scoring.confidence_score,
                "recommended_amount": scoring.recommended_amount,
                "conflict_count": len(conflicts),
                "pattern_count": len(patterns),
                "provider_mode": telemetry.provider_mode,
                "provider_name": telemetry.provider_name,
                "fallback_used": telemetry.fallback_used,
                "latency_ms": telemetry.latency_ms,
            },
        )
    )

    return run


def ensure_initial_investigations(store: JsonStore) -> None:
    """
    Populate initial v1 investigations for all seeded disputes on startup/reset.
    Credit protection: uses LocalDeterministicProvider unless VERTEX_ENABLE_ON_SEED=true.
    """
    settings = get_settings()
    force_local = not settings.vertex_enable_on_seed
    for dispute in store.get_disputes():
        if not store.get_investigations(dispute.dispute_id):
            run_investigation(
                store,
                dispute.dispute_id,
                triggered_by="Initial Seed Analysis",
                force_local_ai=force_local,
            )
