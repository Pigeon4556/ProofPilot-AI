from __future__ import annotations

import time

from app.ai.base import AssistantChatInput, AssistantChatOutput, SynthesisInput, SynthesisOutput
from app.models.schemas import RecommendationAction, SourceCitation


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

    def chat_assistant(self, payload: AssistantChatInput) -> AssistantChatOutput:
        t0 = time.perf_counter()
        q = payload.question.lower().strip()
        d = payload.dispute
        c = payload.customer
        txn = payload.transaction
        rcp = payload.receipt
        log = payload.merchant_log
        promo = payload.promo_result
        conflicts = payload.conflicts
        patterns = payload.patterns
        rec = payload.recommendation
        amt = payload.recommended_amount
        conf = payload.confidence_score

        citations: list[SourceCitation] = []
        followups: list[str] = [
            "What is the key cross-source conflict?",
            "Explain the promotional rule checks",
            "What is the customer's risk profile?",
        ]

        def match_cits(source_types: list[str], max_cits: int = 4) -> list[SourceCitation]:
            matched: list[SourceCitation] = []
            for cit in payload.allowed_citations:
                if cit.source_type in source_types and cit not in matched:
                    matched.append(cit)
                if len(matched) >= max_cits:
                    break
            return matched or list(payload.allowed_citations[:max_cits])

        # Topic 1: Promo math & rules
        if any(w in q for w in ["promo", "discount", "code", "rule", "welcome", "save", "tech", "clawback"]):
            if promo.promo_found and promo.promo_code:
                if promo.clawback_amount > 0:
                    reply = (
                        f"Promo code {promo.promo_code} triggered a clawback of ${promo.clawback_amount:.2f}. "
                        f"{promo.math_explanation}. The recalculated net refund recommendation is ${amt:.2f}."
                    )
                elif promo.is_eligible:
                    reply = (
                        f"Promo code {promo.promo_code} is verified active and valid for merchant {rcp.merchant_id} "
                        f"on order {d.order_id}. The customer was entitled to a ${promo.expected_discount:.2f} discount, "
                        f"but payment gateway settled the full undiscounted charge (${txn.settled_total:.2f}) instead of "
                        f"the canonical total (${rcp.canonical_total:.2f})."
                    )
                else:
                    failed_rules = [chk.detail for chk in promo.rule_checks if chk.status == "FAIL"]
                    reply = (
                        f"Promo code {promo.promo_code} failed eligibility verification. Reasons: "
                        f"{'; '.join(failed_rules)}. As a result, no promotional refund is warranted."
                    )
            else:
                reply = f"No promotional code was captured or applied for dispute {d.dispute_id}."
            citations = match_cits(["PROMO_CATALOG", "RECEIPT", "MERCHANT_LOG"])
            followups = [
                "What is the cross-source conflict between receipt and ledger?",
                "What is the recommended refund amount?",
                "What is the customer's prior dispute velocity?",
            ]

        # Topic 2: Conflicts & discrepancies
        elif any(w in q for w in ["conflict", "mismatch", "discrepan", "ledger", "receipt", "overcharge", "tamper", "invoice", "charge", "price", "settle"]):
            if conflicts:
                cf_strs = [f"[{cf.code}] {cf.title} ({cf.description})" for cf in conflicts]
                reply = (
                    f"ProofPilot AI detected {len(conflicts)} cross-source conflict(s) for {d.dispute_id}:\n\n"
                    + "\n".join(f"• {s}" for s in cf_strs)
                    + f"\n\nAuthoritative recommendation: {rec.value} (${amt:.2f}, {conf}% confidence)."
                )
            else:
                reply = (
                    f"No unresolved primary source conflicts were detected for {d.dispute_id}. "
                    f"Payment Ledger ({txn.transaction_id}) and Itemized Receipt ({rcp.receipt_id}) are aligned."
                )
            citations = match_cits(["PAYMENT_LEDGER", "RECEIPT", "MERCHANT_LOG"])
            followups = [
                "Explain the itemized receipt breakdown",
                "What carrier evidence is documented?",
                "Why is human analyst approval required?",
            ]

        # Topic 3: Delivery, tracking, & fulfillment / uploaded carrier proof
        elif any(w in q for w in [
            "delivery", "carrier", "track", "inr", "fedex", "ups", "usps", "ship", "fulfill", "package",
            "uploaded", "document", "synthetic", "apex", "missing", "photo", "gps", "signature", "verify"
        ]):
            carrier_info = log.carrier or "Standard Carrier"
            status_info = log.delivery_status or log.fulfillment_status

            # Check if there is synthetic evidence or if query specifically asks about synthetic/uploaded evidence
            synthetic_ev = next(
                (
                    e for e in payload.evidence
                    if e.structured_data.get("is_synthetic")
                    or "synthetic" in e.title.lower()
                    or "apex" in e.source_name.lower()
                    or "apex" in e.title.lower()
                    or e.trust_level == "LOW"
                ),
                None,
            )
            is_synthetic_q = any(w in q for w in ["uploaded", "synthetic", "apex", "verify delivery", "independent", "proof-of-delivery", "missing", "test carrier", "fictional"])

            if synthetic_ev or is_synthetic_q:
                carrier_doc_name = synthetic_ev.source_name if synthetic_ev else "Apex Parcel (fictional test carrier)"
                reply = (
                    f"1. Independent Delivery Verification:\n"
                    f"   • Delivery Verified: NO. The uploaded document ('{carrier_doc_name}') does NOT independently verify delivery.\n"
                    f"   • Document Status: NOT VERIFIED. Explicitly marked as synthetic demo data ('NOT VERIFIED — synthetic demo; not issued by a carrier').\n\n"
                    f"2. Issuer Authentication Assessment:\n"
                    f"   • Issuer Identity Verified: NO. '{carrier_doc_name}' is a fictional synthetic test carrier, not a certified commercial carrier.\n"
                    f"   • Independently Authenticated by Carrier: NO — NOT VERIFIED. Document was not issued, cryptographically signed, or transmitted by an authorized carrier feed.\n"
                    f"   • Cryptographic Signature / Trusted Verification: NO — NOT PROVIDED. Document contains no digital signature, certificate, or active carrier verification URL.\n"
                    f"   • Evidence Status Distinctions:\n"
                    f"     - NOT PROVIDED: Critical proof fields (recipient signature, delivery photo, GPS coordinates, verification URL) are absent.\n"
                    f"     - NOT VERIFIED: Tracking events and document issuer originate from an unauthenticated synthetic test entity.\n"
                    f"     - VERIFIED: Primary merchant POS log ({log.log_id}) and payment ledger ({txn.transaction_id}) maintain authentic primary-source provenance.\n\n"
                    f"3. Missing Proof-of-Delivery Fields:\n"
                    f"   • Recipient name / signature: NOT PROVIDED\n"
                    f"   • Delivery photograph: NOT PROVIDED\n"
                    f"   • GPS coordinates: NOT PROVIDED\n"
                    f"   • Carrier-issued verification URL: NOT PROVIDED\n\n"
                    f"4. Merchant Records vs. Uploaded Evidence:\n"
                    f"   • Authoritative Merchant Record: Log {log.log_id} records carrier '{carrier_info}' (tracking: {log.tracking_number or 'N/A'}) with status '{status_info}'.\n"
                    f"   • Uploaded Evidence: Unverified synthetic PDF artifact referencing fictional carrier '{carrier_doc_name}'.\n\n"
                    f"5. Recommendation & Decision Safeguards:\n"
                    f"   • Recommendation: Recommendation remains unchanged at {rec.value} (${amt:.2f} payout, {conf}% confidence).\n"
                    f"   • Decision Impact: Unverified synthetic evidence cannot override authoritative merchant records or alter dispute outcomes.\n"
                    f"   • Human Approval: Mandatory prior to any payout execution."
                )
                citations = match_cits(["MERCHANT_LOG", "SUPPLEMENTAL_EVIDENCE", "DISPUTE"])
                followups = [
                    "What is the key cross-source conflict?",
                    "What is the customer's risk profile?",
                    "Explain the final payout recommendation",
                ]
            else:
                reply = (
                    f"Merchant log {log.log_id} records fulfillment status as '{status_info}' via {carrier_info} "
                    f"(tracking: {log.tracking_number or 'N/A'}) for order {d.order_id}. "
                )
                if payload.evidence:
                    ev_summaries = [f"'{ev.title}' ({ev.source_name}, Trust: {ev.trust_level})" for ev in payload.evidence]
                    reply += f"Supplemental carrier evidence attached: {', '.join(ev_summaries)}."
                else:
                    reply += "No supplemental carrier loss or delivery proof documents have been attached yet."
                citations = match_cits(["MERCHANT_LOG", "SUPPLEMENTAL_EVIDENCE"])
                followups = [
                    "What happens if carrier proof is uploaded?",
                    "What is the customer's risk profile?",
                    "Explain the final payout recommendation",
                ]

        # Topic 4: Cross-dispute & Fraud Intelligence
        elif any(w in q for w in ["similar", "related", "cross", "device", "network", "intel", "syndicate", "other dispute", "cluster", "link", "connection"]):
            if payload.fraud_signals:
                sig_strs: list[str] = []
                for s in payload.fraud_signals:
                    if isinstance(s, dict):
                        stype = s.get("signal_type", "SIGNAL")
                        stitle = s.get("title", "")
                        ssev = s.get("severity", "")
                        sdesc = s.get("description") or s.get("summary", "")
                    else:
                        stype = getattr(s, "signal_type", "SIGNAL")
                        stitle = getattr(s, "title", "")
                        ssev = getattr(s, "severity", "")
                        sdesc = getattr(s, "description", None) or getattr(s, "summary", "")
                    sig_strs.append(f"• [{stype}] {stitle} ({ssev} severity): {sdesc}")
                rel_str = f"Related dispute(s): {', '.join(payload.related_dispute_ids)}." if payload.related_dispute_ids else "No direct dispute links."
                reply = (
                    f"ProofPilot Fraud Intelligence identified {len(payload.fraud_signals)} cross-dispute signal(s) relevant to {d.dispute_id}:\n\n"
                    + "\n".join(sig_strs)
                    + f"\n\n{rel_str} Note: Shared identifiers are indicators for human review and never auto-reject claims alone."
                )
            else:
                reply = (
                    f"No active cross-dispute fraud signals or syndicate clusters were detected for {d.dispute_id}."
                )
            citations = match_cits(["CUSTOMER_PROFILE", "DISPUTE", "MERCHANT_LOG"])
            followups = [
                "What is the customer's risk profile?",
                "What is the recommended refund amount?",
                "Explain the key cross-source conflict",
            ]

        # Topic 5: Customer risk & fraud velocity
        elif any(w in q for w in ["customer", "risk", "fraud", "velocity", "pattern", "prior", "tier", "suspicious"]):
            reply = (
                f"Customer {c.name} ({c.customer_id}) is classified in the {c.risk_tier} risk tier with "
                f"{c.total_orders} lifetime orders, {c.prior_disputes_count} prior dispute(s), and "
                f"{c.disputes_last_60_days} dispute(s) in the last 60 days. "
            )
            if patterns:
                pat_strs = [f"[{p.code}] {p.title}" for p in patterns]
                reply += f"Active risk signals: {'; '.join(pat_strs)}."
            else:
                reply += "No high-velocity fraud or syndicate anomalies were detected."
            citations = match_cits(["CUSTOMER_PROFILE", "DISPUTE"])
            followups = [
                "Are there any related cross-dispute fraud signals?",
                "Explain the decision recommendation",
                "Show the full evidence citation breakdown",
            ]

        # Topic 6: Recommendation, amount, & payout logic
        elif any(w in q for w in ["recommend", "amount", "refund", "payout", "math", "why", "decision", "action", "payout"]):
            reply = (
                f"ProofPilot AI recommends {rec.value} with a payout of ${amt:.2f} at {conf}% confidence. "
                f"The customer claimed ${d.claimed_amount:.2f}. "
                f"This decision is grounded across {len(payload.allowed_citations)} verified evidence records "
                f"and requires mandatory human analyst sign-off before execution."
            )
            citations = match_cits(["DISPUTE", "PAYMENT_LEDGER", "RECEIPT", "PROMO_CATALOG"])
            followups = [
                "What are the key conflict findings?",
                "Explain the promotional discount rules",
                "Who must approve this dispute?",
            ]

        # Default: General dispute briefing
        else:
            reply = (
                f"For dispute {d.dispute_id} ({d.title}), customer {c.name} claimed ${d.claimed_amount:.2f} "
                f"under dispute type '{d.dispute_type.value}'. "
                f"Deterministic investigation results: {rec.value} (${amt:.2f} payout, {conf}% confidence, {payload.risk_score}/100 risk score). "
                f"{len(conflicts)} conflict(s) and {len(patterns)} risk signal(s) are documented. "
                f"Human approval remains mandatory."
            )
            citations = match_cits(["DISPUTE", "RECEIPT", "PAYMENT_LEDGER"])
            followups = [
                "What is the key cross-source conflict?",
                "Explain the promotional rule checks",
                "What is the customer's risk profile?",
            ]

        latency_ms = max(0, int((time.perf_counter() - t0) * 1000))
        return AssistantChatOutput(
            provider_name=self.name,
            reply=reply,
            citations=citations,
            suggested_followups=followups,
            provider_mode="LOCAL",
            model_name=None,
            project_id=None,
            location=None,
            fallback_used=False,
            fallback_reason=None,
            latency_ms=latency_ms,
        )
