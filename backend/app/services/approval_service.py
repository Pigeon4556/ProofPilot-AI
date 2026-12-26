from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from app.models.schemas import (
    AuditLogEntry,
    DisputeStatus,
    HumanApprovalRecord,
    HumanApprovalRequest,
    HumanDecisionType,
    RecommendationAction,
)
from app.repositories.json_store import JsonStore


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def submit_human_approval(
    store: JsonStore,
    dispute_id: str,
    payload: HumanApprovalRequest,
) -> HumanApprovalRecord:
    dispute = store.get_dispute(dispute_id)
    if not dispute:
        raise KeyError(f"Dispute {dispute_id} not found")

    runs = store.get_investigations(dispute_id)
    if not runs:
        raise ValueError(f"Dispute {dispute_id} must be investigated before human approval")
    latest = runs[-1]

    # Determine final action, amount, and status
    if payload.decision == HumanDecisionType.APPROVE_RECOMMENDATION:
        final_action = latest.recommendation
        final_amount = latest.recommended_amount
    elif payload.decision == HumanDecisionType.ESCALATE:
        final_action = RecommendationAction.ESCALATE_FRAUD_REVIEW
        final_amount = 0.0
    elif payload.decision == HumanDecisionType.REQUEST_MORE_INFO:
        final_action = RecommendationAction.REQUEST_MORE_EVIDENCE
        final_amount = 0.0
    else:  # OVERRIDE_DECISION
        final_action = payload.final_action or latest.recommendation
        final_amount = (
            payload.final_amount
            if payload.final_amount is not None
            else (
                dispute.claimed_amount
                if final_action == RecommendationAction.APPROVE_REFUND
                else latest.recommended_amount
            )
        )

    status_map = {
        RecommendationAction.APPROVE_REFUND: DisputeStatus.APPROVED,
        RecommendationAction.PARTIAL_REFUND: DisputeStatus.APPROVED,
        RecommendationAction.REJECT_CLAIM: DisputeStatus.REJECTED,
        RecommendationAction.ESCALATE_FRAUD_REVIEW: DisputeStatus.ESCALATED,
        RecommendationAction.REQUEST_MORE_EVIDENCE: DisputeStatus.NEEDS_INFO,
    }
    new_status = status_map[final_action]

    now = _utc_now()
    approval = HumanApprovalRecord(
        approval_id=f"APR-{uuid4().hex[:8].upper()}",
        dispute_id=dispute_id,
        investigation_version=latest.version,
        decision=payload.decision,
        final_action=final_action,
        final_amount=round(final_amount, 2),
        reviewer_name=payload.reviewer_name,
        reviewer_role=payload.reviewer_role,
        note=payload.note,
        decided_at=now,
    )
    store.add_approval(approval)

    dispute.status = new_status
    dispute.updated_at = now
    dispute.final_decision = approval
    store.save_dispute(dispute)

    store.add_audit_log(
        AuditLogEntry(
            audit_id=f"AUD-{uuid4().hex[:8].upper()}",
            timestamp=now,
            dispute_id=dispute_id,
            event_type="HUMAN_APPROVAL",
            actor=f"{payload.reviewer_name} ({payload.reviewer_role})",
            title=f"Human decision recorded: {payload.decision.value} → {final_action.value}",
            detail=f"Final payout: ${approval.final_amount:,.2f}. Note: {payload.note}",
            metadata={
                "approval_id": approval.approval_id,
                "investigation_version": latest.version,
                "decision": payload.decision.value,
                "final_action": final_action.value,
                "final_amount": approval.final_amount,
            },
        )
    )

    return approval
