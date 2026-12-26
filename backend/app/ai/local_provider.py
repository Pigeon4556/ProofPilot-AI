from __future__ import annotations

import time

from app.ai.base import SynthesisInput, SynthesisOutput
from app.models.schemas import RecommendationAction


class LocalDeterministicProvider:
    """Offline deterministic reasoning provider used during local development."""

    name = "local-deterministic-v1"

    def synthesize(self, payload: SynthesisInput) -> SynthesisOutput:
        t0 = time.perf_counter()
        d = payload.dispute
        rec = payload.recommendation
        amt = payload.recommended_amount
        conf = payload.confidence_score
        promo = payload.promo_result
        conflicts = payload.conflicts
        patterns = payload.patterns

        summary_map = {
            RecommendationAction.APPROVE_REFUND: (
                f"Evidence across independent sources supports approving a full refund of ${amt:,.2f} "
                f"for {d.dispute_id} ({conf}% confidence). Verified source records align with the customer's claim."
            ),
            RecommendationAction.PARTIAL_REFUND: (
                f"Independent bill and promo-rule verification supports a partial refund of ${amt:,.2f} "
                f"(instead of the claimed ${d.claimed_amount:,.2f}) at {conf}% confidence due to promotional terms."
            ),
            RecommendationAction.REJECT_CLAIM: (
                f"Cross-source proof contradicts the claim on {d.dispute_id}. Recommend rejecting the claim "
                f"($0.00 payout) at {conf}% confidence pending human approval."
            ),
            RecommendationAction.REQUEST_MORE_EVIDENCE: (
                f"Current independent records are insufficient or awaiting final settlement/carrier confirmation "
                f"for {d.dispute_id}. Recommend requesting additional evidence before any payout ({conf}% confidence)."
            ),
            RecommendationAction.ESCALATE_FRAUD_REVIEW: (
                f"High-severity conflicts and suspicious patterns were detected on {d.dispute_id}. "
                f"Recommend escalating immediately to the Fraud Review Team with payout held ({conf}% confidence)."
            ),
        }

        points: list[str] = []

        if promo.promo_found and promo.promo_code:
            if promo.clawback_amount > 0:
                points.append(
                    f"Promo {promo.promo_code} clawback triggered: {promo.math_explanation}"
                )
            elif promo.is_eligible:
                points.append(
                    f"Promo {promo.promo_code} passed eligibility checks; expected discount ${promo.expected_discount:,.2f} "
                    f"vs. applied ${promo.applied_discount:,.2f}."
                )
            else:
                failed = [c.label for c in promo.rule_checks if c.status == "FAIL"]
                points.append(
                    f"Promo {promo.promo_code} failed {len(failed)} rule(s): {', '.join(failed)}."
                )

        if conflicts:
            top = conflicts[0]
            points.append(
                f"Key cross-source conflict [{top.code}]: {top.source_a} ({top.source_a_value}) vs. "
                f"{top.source_b} ({top.source_b_value})."
            )
            if len(conflicts) > 1:
                points.append(f"{len(conflicts) - 1} additional conflict(s) documented in the evidence matrix.")
        else:
            points.append("No unresolved monetary or fulfillment contradictions detected across primary sources.")

        if patterns:
            names = ", ".join(p.title for p in patterns[:3])
            points.append(f"Detected {len(patterns)} suspicious/risk signal(s): {names}.")
        else:
            points.append(
                f"Customer {payload.customer.name} ({payload.customer.risk_tier} risk, "
                f"{payload.customer.total_orders} orders, {payload.customer.prior_disputes_count} prior disputes) shows no fraud anomalies."
            )

        if payload.evidence:
            latest_ev = payload.evidence[-1]
            points.append(
                f"Investigation v{payload.version} incorporates {len(payload.evidence)} supplemental evidence item(s), "
                f"most recently '{latest_ev.title}' ({latest_ev.source_name})."
            )

        points.append("Human-in-the-loop gate active: decision cannot be finalized without explicit analyst approval.")

        latency_ms = max(0, int((time.perf_counter() - t0) * 1000))
        return SynthesisOutput(
            provider_name=self.name,
            executive_summary=summary_map[rec],
            rationale_points=points,
            provider_mode="LOCAL",
            model_name=None,
            project_id=None,
            location=None,
            fallback_used=False,
            fallback_reason=None,
            latency_ms=latency_ms,
            cited_highlights=list(payload.allowed_citations[:6]),
        )
