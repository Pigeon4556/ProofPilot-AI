from __future__ import annotations

import logging
from typing import Any

from app.models.schemas import (
    ConflictDiffItem,
    DisputeTimelineResponse,
    EvidenceDiffItem,
    InvestigationRun,
    PatternDiffItem,
    SourceCitation,
    TimelineActorType,
    TimelineEvent,
    VersionComparisonResponse,
)
from app.repositories.json_store import JsonStore
from app.services.citations import dedupe_citations

logger = logging.getLogger(__name__)


def build_dispute_timeline(store: JsonStore, dispute_id: str) -> DisputeTimelineResponse:
    """
    Constructs a complete, chronological timeline of all verifiable dispute events:
    Case intake -> Automated runs -> Evidence uploads -> Analyst attachments -> Reassessments -> Approvals -> Copilot queries.
    Enforces strict dispute isolation and read-only behavior.
    """
    dispute = store.get_dispute(dispute_id)
    if not dispute:
        raise KeyError(f"Dispute {dispute_id} not found")

    events: list[TimelineEvent] = []

    # 1. Case Creation / Intake Event
    events.append(
        TimelineEvent(
            event_id=f"EVT-INTAKE-{dispute.dispute_id}",
            dispute_id=dispute_id,
            event_type="CASE_CREATED",
            timestamp=dispute.opened_at,
            title=f"Dispute Intake: {dispute.title}",
            description=(
                f"Customer {dispute.customer_name} initiated dispute under claim '{dispute.dispute_type.value}'. "
                f"Claimed amount: ${dispute.claimed_amount:,.2f}."
                + (f" Claimed promo code: {dispute.claimed_promo_code}." if dispute.claimed_promo_code else "")
            ),
            actor=dispute.customer_name,
            actor_type=TimelineActorType.CUSTOMER,
            metadata={
                "dispute_type": dispute.dispute_type.value,
                "claimed_amount": dispute.claimed_amount,
                "claimed_promo_code": dispute.claimed_promo_code,
                "merchant_name": dispute.merchant_name,
            },
        )
    )

    # 2. Investigation Runs & Reassessments
    investigations = store.get_investigations(dispute_id)
    for run in investigations:
        is_v1 = run.version == 1
        actor_type = TimelineActorType.AI_AGENT if "gemini" in run.provider.lower() else TimelineActorType.SYSTEM
        
        title = (
            f"Initial Investigation Complete (v1): {run.recommendation.value}"
            if is_v1
            else f"Case Reassessment Complete (v{run.version}): {run.recommendation.value}"
        )
        
        desc = run.executive_summary
        if run.diff_from_previous:
            desc = f"Triggered by: {run.triggered_by}. {run.diff_from_previous.summary}"

        events.append(
            TimelineEvent(
                event_id=f"EVT-RUN-{run.run_id}",
                dispute_id=dispute_id,
                event_type="INVESTIGATION_RUN" if is_v1 else "REASSESSMENT_TRIGGERED",
                timestamp=run.created_at,
                title=title,
                description=desc,
                actor=f"ProofPilot Engine ({run.provider})",
                actor_type=actor_type,
                related_version=run.version,
                related_evidence_ids=run.evidence_ids_used,
                citations=run.recommendation_citations,
                metadata={
                    "run_id": run.run_id,
                    "version": run.version,
                    "recommendation": run.recommendation.value,
                    "recommended_amount": run.recommended_amount,
                    "confidence_score": run.confidence_score,
                    "confidence_label": run.confidence_label,
                    "risk_score": run.risk_score,
                    "conflict_count": len(run.conflicts),
                    "pattern_count": len(run.suspicious_patterns),
                    "provider_mode": run.provider_telemetry.provider_mode,
                    "provider_name": run.provider_telemetry.provider_name,
                    "fallback_used": run.provider_telemetry.fallback_used,
                },
            )
        )

    # 3. Attached Verified Evidence
    evidence_items = store.get_evidence(dispute_id)
    for ev in evidence_items:
        events.append(
            TimelineEvent(
                event_id=f"EVT-EVD-{ev.evidence_id}",
                dispute_id=dispute_id,
                event_type="EVIDENCE_CONFIRMED" if ev.structured_data.get("analyst_confirmed") else "EVIDENCE_ADDED",
                timestamp=ev.submitted_at,
                title=f"Evidence Attached: {ev.title}",
                description=f"Source: {ev.source_name} ({ev.evidence_type.value}). {ev.summary}",
                actor=ev.submitted_by,
                actor_type=TimelineActorType.ANALYST,
                related_evidence_ids=[ev.evidence_id],
                metadata={
                    "evidence_id": ev.evidence_id,
                    "evidence_type": ev.evidence_type.value,
                    "trust_level": ev.trust_level,
                    "upload_id": ev.structured_data.get("upload_id"),
                    "sha256_checksum": ev.structured_data.get("sha256_checksum"),
                    "analyst_confirmed": ev.structured_data.get("analyst_confirmed", False),
                },
            )
        )

    # 4. Human Approval / Rejection Decisions
    approvals = store.get_approvals(dispute_id)
    for app in approvals:
        decision_val = app.decision.value if hasattr(app.decision, "value") else str(app.decision)
        is_approval = decision_val in ("APPROVE_RECOMMENDATION", "OVERRIDE_DECISION")
        events.append(
            TimelineEvent(
                event_id=f"EVT-APP-{app.approval_id}",
                dispute_id=dispute_id,
                event_type="HUMAN_APPROVAL" if is_approval else "HUMAN_REJECTION",
                timestamp=app.decided_at,
                title=f"Human Decision ({decision_val}): {app.final_action.value}",
                description=f"Analyst Note: {app.note}. Final authorized amount: ${app.final_amount:,.2f}.",
                actor=f"{app.reviewer_name} ({app.reviewer_role})",
                actor_type=TimelineActorType.ANALYST,
                related_version=app.investigation_version,
                metadata={
                    "approval_id": app.approval_id,
                    "decision": decision_val,
                    "final_action": app.final_action.value,
                    "final_amount": app.final_amount,
                    "reviewer_name": app.reviewer_name,
                    "reviewer_role": app.reviewer_role,
                    "note": app.note,
                },
            )
        )

    # 5. Additional Audit Logs (e.g. Document Uploads, AI Assistant Queries)
    audit_logs = store.get_audit_logs(dispute_id)
    seen_evidence_ids = {e.evidence_id for e in evidence_items}
    for log in audit_logs:
        if log.event_type == "EVIDENCE_UPLOADED":
            events.append(
                TimelineEvent(
                    event_id=f"EVT-UPL-{log.audit_id}",
                    dispute_id=dispute_id,
                    event_type="EVIDENCE_UPLOADED",
                    timestamp=log.timestamp,
                    title=log.title,
                    description=log.detail,
                    actor=log.actor,
                    actor_type=TimelineActorType.SYSTEM,
                    metadata=log.metadata,
                )
            )
        elif log.event_type == "AI_ASSISTANT_QUERY":
            events.append(
                TimelineEvent(
                    event_id=f"EVT-AI-{log.audit_id}",
                    dispute_id=dispute_id,
                    event_type="AI_ASSISTANT_QUERY",
                    timestamp=log.timestamp,
                    title=log.title,
                    description=log.detail,
                    actor=log.actor,
                    actor_type=TimelineActorType.ANALYST,
                    citations=[
                        SourceCitation.model_validate(c)
                        for c in log.metadata.get("citations", [])
                        if isinstance(c, dict)
                    ],
                    metadata=log.metadata,
                )
            )

    # Sort all events chronologically (earliest to latest)
    events.sort(key=lambda x: x.timestamp)

    return DisputeTimelineResponse(
        dispute_id=dispute_id,
        total_events=len(events),
        events=events,
    )


def compare_investigation_versions(
    store: JsonStore,
    dispute_id: str,
    v1_version: int,
    v2_version: int,
) -> VersionComparisonResponse:
    """
    Computes a side-by-side transparent differential between two investigation versions.
    Highlights:
      - Recommendation action changes & amount deltas
      - Confidence score & risk score trajectories
      - Added, retained, and resolved conflicts
      - Added, retained, and resolved suspicious patterns
      - Evidence items used (added vs removed vs retained)
      - Citation differential
    """
    dispute = store.get_dispute(dispute_id)
    if not dispute:
        raise KeyError(f"Dispute {dispute_id} not found")

    investigations = store.get_investigations(dispute_id)
    runs_by_version: dict[int, InvestigationRun] = {r.version: r for r in investigations}

    if v1_version not in runs_by_version:
        raise ValueError(f"Investigation version v{v1_version} does not exist for dispute {dispute_id}")
    if v2_version not in runs_by_version:
        raise ValueError(f"Investigation version v{v2_version} does not exist for dispute {dispute_id}")

    v1 = runs_by_version[v1_version]
    v2 = runs_by_version[v2_version]

    # Deliberate ordering for delta calculations: v2 minus v1
    amt_delta = round(v2.recommended_amount - v1.recommended_amount, 2)
    conf_delta = v2.confidence_score - v1.confidence_score
    risk_delta = v2.risk_score - v1.risk_score
    rec_changed = v1.recommendation != v2.recommendation

    # 1. Evidence Diff
    all_evidence = {e.evidence_id: e for e in store.get_evidence(dispute_id)}
    v1_ev_ids = set(v1.evidence_ids_used)
    v2_ev_ids = set(v2.evidence_ids_used)

    evidence_diff: list[EvidenceDiffItem] = []
    combined_ev_ids = v1_ev_ids | v2_ev_ids
    for eid in sorted(combined_ev_ids):
        ev_item = all_evidence.get(eid)
        if eid in v2_ev_ids and eid not in v1_ev_ids:
            st = "ADDED_IN_V2"
        elif eid in v1_ev_ids and eid not in v2_ev_ids:
            st = "REMOVED_IN_V2"
        else:
            st = "PRESENT_IN_BOTH"

        evidence_diff.append(
            EvidenceDiffItem(
                evidence_id=eid,
                title=ev_item.title if ev_item else f"Evidence {eid}",
                evidence_type=ev_item.evidence_type.value if ev_item else "UNKNOWN",
                source_name=ev_item.source_name if ev_item else "Unknown Source",
                status=st,
                trust_level=ev_item.trust_level if ev_item else "HIGH",
                summary=ev_item.summary if ev_item else "",
            )
        )

    # 2. Conflict Findings Diff
    v1_conflicts = {c.code: c for c in v1.conflicts}
    v2_conflicts = {c.code: c for c in v2.conflicts}
    conflict_diff: list[ConflictDiffItem] = []

    for code in sorted(set(v1_conflicts.keys()) | set(v2_conflicts.keys())):
        if code in v2_conflicts and code not in v1_conflicts:
            c = v2_conflicts[code]
            status = "NEW"
        elif code in v1_conflicts and code not in v2_conflicts:
            c = v1_conflicts[code]
            status = "RESOLVED"
        else:
            c = v2_conflicts[code]
            status = "RETAINED"

        conflict_diff.append(
            ConflictDiffItem(
                code=c.code,
                title=c.title,
                severity=c.severity,
                status=status,
                description=c.description,
                citations=c.citations,
            )
        )

    # 3. Suspicious Patterns Diff
    v1_patterns = {p.code: p for p in v1.suspicious_patterns}
    v2_patterns = {p.code: p for p in v2.suspicious_patterns}
    pattern_diff: list[PatternDiffItem] = []

    for code in sorted(set(v1_patterns.keys()) | set(v2_patterns.keys())):
        if code in v2_patterns and code not in v1_patterns:
            p = v2_patterns[code]
            status = "NEW"
        elif code in v1_patterns and code not in v2_patterns:
            p = v1_patterns[code]
            status = "RESOLVED"
        else:
            p = v2_patterns[code]
            status = "RETAINED"

        pattern_diff.append(
            PatternDiffItem(
                code=p.code,
                title=p.title,
                severity=p.severity,
                status=status,
                description=p.description,
                citations=p.citations,
            )
        )

    # 4. Citations Diff
    def cit_key(c: SourceCitation) -> tuple[str, str, str]:
        st = c.source_type.value if hasattr(c.source_type, "value") else str(c.source_type)
        return (st, str(c.record_id), str(c.field_path))

    v1_cit_map = {cit_key(c): c for c in v1.recommendation_citations}
    v2_cit_map = {cit_key(c): c for c in v2.recommendation_citations}

    new_citations = [c for k, c in v2_cit_map.items() if k not in v1_cit_map]
    resolved_citations = [c for k, c in v1_cit_map.items() if k not in v2_cit_map]

    # 5. Natural Summary Generation
    if v1_version == v2_version:
        summary_text = (
            f"Both selected versions are identical (v{v1_version}). "
            f"Recommendation: {v1.recommendation.value}, Confidence: {v1.confidence_score}%, Amount: ${v1.recommended_amount:,.2f}."
        )
    else:
        parts: list[str] = []
        if rec_changed:
            parts.append(f"Recommendation shifted from {v1.recommendation.value} to {v2.recommendation.value}")
        else:
            parts.append(f"Recommendation remained constant at {v1.recommendation.value}")

        if amt_delta != 0:
            parts.append(f"recommended refund adjusted by {'+' if amt_delta > 0 else ''}${amt_delta:,.2f} (from ${v1.recommended_amount:,.2f} to ${v2.recommended_amount:,.2f})")
        if conf_delta != 0:
            parts.append(f"confidence score shifted by {'+' if conf_delta > 0 else ''}{conf_delta}% (from {v1.confidence_score}% to {v2.confidence_score}%)")
        if risk_delta != 0:
            parts.append(f"risk score shifted by {'+' if risk_delta > 0 else ''}{risk_delta} pts")

        added_ev_count = sum(1 for e in evidence_diff if e.status == "ADDED_IN_V2")
        resolved_conf_count = sum(1 for c in conflict_diff if c.status == "RESOLVED")

        if added_ev_count > 0:
            parts.append(f"{added_ev_count} new evidence item(s) integrated")
        if resolved_conf_count > 0:
            parts.append(f"{resolved_conf_count} cross-source conflict(s) resolved")

        summary_text = "; ".join(parts) + "."

    reassessment_cause = v2.triggered_by if v2_version != v1_version else None

    return VersionComparisonResponse(
        dispute_id=dispute_id,
        v1_version=v1_version,
        v2_version=v2_version,
        v1_created_at=v1.created_at,
        v2_created_at=v2.created_at,
        v1_triggered_by=v1.triggered_by,
        v2_triggered_by=v2.triggered_by,
        v1_provider=v1.provider,
        v2_provider=v2.provider,
        v1_recommendation=v1.recommendation,
        v2_recommendation=v2.recommendation,
        recommendation_changed=rec_changed,
        v1_amount=v1.recommended_amount,
        v2_amount=v2.recommended_amount,
        amount_delta=amt_delta,
        v1_confidence=v1.confidence_score,
        v2_confidence=v2.confidence_score,
        confidence_delta=conf_delta,
        v1_confidence_label=v1.confidence_label,
        v2_confidence_label=v2.confidence_label,
        v1_risk_score=v1.risk_score,
        v2_risk_score=v2.risk_score,
        risk_score_delta=risk_delta,
        summary=summary_text,
        reassessment_cause=reassessment_cause,
        evidence_diff=evidence_diff,
        conflict_diff=conflict_diff,
        pattern_diff=pattern_diff,
        v1_citations=v1.recommendation_citations,
        v2_citations=v2.recommendation_citations,
        new_citations=new_citations,
        resolved_citations=resolved_citations,
        v1_summary=v1.executive_summary,
        v2_summary=v2.executive_summary,
    )
