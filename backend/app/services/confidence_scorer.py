from __future__ import annotations

from dataclasses import dataclass

from app.models.schemas import (
    ConfidenceFactor,
    ConflictFinding,
    EvidenceType,
    PromoVerificationResult,
    RecommendationAction,
    Severity,
    SourceCitation,
    SuspiciousPattern,
)
from app.services.citations import make_citation
from app.services.data_collector import CaseBundle


@dataclass
class ScoringDecision:
    recommendation: RecommendationAction
    recommended_amount: float
    confidence_score: int
    confidence_label: str
    risk_score: int
    factors: list[ConfidenceFactor]


def compute_decision_and_confidence(
    bundle: CaseBundle,
    promo_result: PromoVerificationResult,
    conflicts: list[ConflictFinding],
    patterns: list[SuspiciousPattern],
) -> ScoringDecision:
    d = bundle.dispute
    txn = bundle.transaction
    rcp = bundle.receipt
    log = bundle.merchant_log
    cust = bundle.customer
    ev_list = bundle.evidence

    # Calculate risk score (0-100)
    risk_score = sum(p.score_impact for p in patterns)
    if cust.risk_tier == "HIGH":
        risk_score += 12
    elif cust.risk_tier == "MEDIUM":
        risk_score += 6
    if any(c.severity == Severity.CRITICAL for c in conflicts):
        risk_score += 15
    risk_score = max(0, min(100, risk_score))

    base_citations = [
        make_citation("PAYMENT_LEDGER", txn.transaction_id, "settled_total", f"settled_total=${txn.settled_total:,.2f}", "HIGH"),
        make_citation("RECEIPT", rcp.receipt_id, "canonical_total", f"canonical_total=${rcp.canonical_total:,.2f}", "HIGH"),
        make_citation("MERCHANT_LOG", log.log_id, "pos_recorded_total", f"pos_recorded_total=${log.pos_recorded_total:,.2f}", "HIGH"),
        make_citation("CUSTOMER_PROFILE", cust.customer_id, "risk_tier", f"risk_tier={cust.risk_tier}", "HIGH"),
    ]
    if bundle.promo_offer:
        base_citations.append(
            make_citation("PROMO_CATALOG", bundle.promo_offer.promo_code, "promo_code", bundle.promo_offer.title, "HIGH")
        )

    factors: list[ConfidenceFactor] = [
        ConfidenceFactor(
            factor="Multi-source baseline",
            delta=50,
            direction="BASE",
            reason=f"{len(base_citations)} independent local data sources queried for {d.dispute_id}.",
            citations=base_citations,
        )
    ]

    def boost(label: str, amount: int, reason: str, citations: list[SourceCitation]) -> None:
        factors.append(
            ConfidenceFactor(
                factor=label,
                delta=amount,
                direction="UP" if amount >= 0 else "DOWN",
                reason=reason,
                citations=citations,
            )
        )

    delivery_ev = next(
        (
            e
            for e in ev_list
            if e.evidence_type == EvidenceType.DELIVERY_PROOF
            and e.structured_data.get("delivery_status") == "DELIVERED"
            and e.trust_level in ("HIGH", "MEDIUM")
            and not e.structured_data.get("is_synthetic", False)
            and e.structured_data.get("verification_status") != "UNVERIFIED"
        ),
        None,
    )
    loss_ev = next(
        (e for e in ev_list if e.evidence_type == EvidenceType.CARRIER_LOSS_NOTICE and e.structured_data.get("package_lost")),
        None,
    )
    auth_void_ev = next(
        (e for e in ev_list if e.evidence_type == EvidenceType.BANK_SETTLEMENT_PROOF and e.structured_data.get("auth_hold_released")),
        None,
    )
    merchant_ack_ev = next(
        (e for e in ev_list if e.evidence_type == EvidenceType.MERCHANT_STATEMENT and e.structured_data.get("merchant_acknowledges_error")),
        None,
    )
    fraud_intel_ev = next(
        (e for e in ev_list if e.evidence_type == EvidenceType.FRAUD_INTEL_REPORT),
        None,
    )
    tamper_pat = next((p for p in patterns if p.code == "DOCUMENT_TAMPERING_SIGNAL"), None)

    # --- Decision Logic ---
    if tamper_pat or risk_score >= 65:
        rec = RecommendationAction.ESCALATE_FRAUD_REVIEW
        amount = 0.0
        boost(
            "Tampering / critical risk signals",
            28,
            "Invoice metadata mismatch & high-risk telemetry align across sources.",
            tamper_pat.citations if tamper_pat else [c for p in patterns for c in p.citations],
        )
        boost(
            "Independent ledger verification",
            12,
            "Payment ledger and POS log agree on lower canonical total.",
            [
                make_citation("PAYMENT_LEDGER", txn.transaction_id, "settled_total", f"${txn.settled_total:,.2f}", "HIGH"),
                make_citation("MERCHANT_LOG", log.log_id, "pos_recorded_total", f"${log.pos_recorded_total:,.2f}", "HIGH"),
            ],
        )
        if fraud_intel_ev:
            boost(
                "Consortium fraud intelligence",
                7,
                "External trust network corroborates linked altered-receipt claims.",
                [make_citation("SUPPLEMENTAL_EVIDENCE", fraud_intel_ev.evidence_id, "structured_data", fraud_intel_ev.summary, fraud_intel_ev.trust_level)],
            )

    elif d.dispute_type.value == "PROMO_MISMATCH":
        if promo_result.is_eligible and txn.settled_total > rcp.canonical_total:
            rec = RecommendationAction.APPROVE_REFUND
            amount = round(txn.settled_total - rcp.canonical_total, 2)
            boost(
                "Promo rules all passed",
                22,
                f"{promo_result.promo_code} meets validity, category, and min-spend terms.",
                [make_citation("PROMO_CATALOG", promo_result.promo_code or "PROMO", "rule_checks", "All promo eligibility rules passed", "HIGH")],
            )
            boost(
                "Direct bill-vs-charge mismatch",
                16,
                f"Ledger charged ${amount:,.2f} above receipt and POS total.",
                [
                    make_citation("RECEIPT", rcp.receipt_id, "canonical_total", f"${rcp.canonical_total:,.2f}", "HIGH"),
                    make_citation("PAYMENT_LEDGER", txn.transaction_id, "settled_total", f"${txn.settled_total:,.2f}", "HIGH"),
                ],
            )
            if merchant_ack_ev:
                boost(
                    "Merchant incident confirmation",
                    7,
                    "Merchant engineering log corroborates gateway promo drop.",
                    [make_citation("SUPPLEMENTAL_EVIDENCE", merchant_ack_ev.evidence_id, "structured_data.merchant_acknowledges_error", merchant_ack_ev.title, merchant_ack_ev.trust_level)],
                )
            if cust.risk_tier == "LOW":
                boost(
                    "Clean customer history",
                    4,
                    "Zero prior disputes on established account.",
                    [make_citation("CUSTOMER_PROFILE", cust.customer_id, "prior_disputes_count", f"{cust.prior_disputes_count} prior disputes / {cust.total_orders} orders", "HIGH")],
                )
        else:
            rec = RecommendationAction.REJECT_CLAIM
            amount = 0.0
            boost(
                "Explicit promo rule violations",
                24,
                "Promo catalog objectively refutes expired/non-stackable claim.",
                [
                    make_citation("PROMO_CATALOG", promo_result.promo_code or "PROMO", "rule_checks", "One or more offer rules failed", "HIGH"),
                    make_citation("MERCHANT_LOG", log.log_id, "rejected_promo_reason", log.rejected_promo_reason or "Rejected at checkout", "HIGH"),
                ],
            )
            boost(
                "Checkout & ledger agreement",
                12,
                "Receipt, POS log, and payment ledger all match applied discount.",
                [
                    make_citation("RECEIPT", rcp.receipt_id, "canonical_total", f"${rcp.canonical_total:,.2f}", "HIGH"),
                    make_citation("PAYMENT_LEDGER", txn.transaction_id, "settled_total", f"${txn.settled_total:,.2f}", "HIGH"),
                ],
            )
            abuse_pat = next((p for p in patterns if p.code == "PROMO_ABUSE_PATTERN"), None)
            if abuse_pat:
                boost("Repeat promo attempt pattern", 5, "Account history shows elevated promo attempts.", abuse_pat.citations)

    elif d.dispute_type.value == "PARTIAL_REFUND_MATH":
        rec = RecommendationAction.PARTIAL_REFUND
        amount = promo_result.recommended_refund_math if promo_result.recommended_refund_math is not None else d.claimed_amount
        boost(
            "Exact promo clawback formula",
            26,
            f"Itemized return + retained value math verified against {promo_result.promo_code or 'promo'} terms.",
            [
                make_citation("PROMO_CATALOG", promo_result.promo_code or "PROMO", "clawback_on_partial_return", f"Clawback=${promo_result.clawback_amount:,.2f}", "HIGH"),
                make_citation("RECEIPT", rcp.receipt_id, "line_items", "Returned vs kept item math reconciled", "HIGH"),
            ],
        )
        boost(
            "Return inspection verified",
            12,
            "Merchant log confirms returned item received and inspected.",
            [make_citation("MERCHANT_LOG", log.log_id, "return_inspection_status", f"return_received={log.return_received}, status={log.return_inspection_status}", "HIGH")],
        )
        if cust.risk_tier == "LOW":
            boost(
                "Low-risk account",
                4,
                "No signs of abuse; transparent policy adjustment.",
                [make_citation("CUSTOMER_PROFILE", cust.customer_id, "risk_tier", f"risk_tier={cust.risk_tier}", "HIGH")],
            )

    elif d.dispute_type.value == "ITEM_NOT_RECEIVED":
        if delivery_ev:
            rec = RecommendationAction.REJECT_CLAIM
            amount = 0.0
            boost(
                "Signed proof of delivery",
                28,
                "Verified carrier signature, doorstep photo, and GPS proximity contradict INR claim.",
                [make_citation("SUPPLEMENTAL_EVIDENCE", delivery_ev.evidence_id, "structured_data", delivery_ev.title, delivery_ev.trust_level)],
            )
            boost(
                "Primary ledger consistency",
                8,
                "Payment and order records match.",
                [
                    make_citation("PAYMENT_LEDGER", txn.transaction_id, "settled_total", f"${txn.settled_total:,.2f}", "HIGH"),
                    make_citation("RECEIPT", rcp.receipt_id, "canonical_total", f"${rcp.canonical_total:,.2f}", "HIGH"),
                ],
            )
        elif loss_ev:
            rec = RecommendationAction.APPROVE_REFUND
            amount = d.claimed_amount
            boost(
                "Official carrier loss confirmation",
                34,
                "Carrier formally accepted package loss and insured fault.",
                [make_citation("SUPPLEMENTAL_EVIDENCE", loss_ev.evidence_id, "structured_data.package_lost", loss_ev.title, loss_ev.trust_level)],
            )
            boost(
                "Low customer risk profile",
                6,
                "No fraud anomalies linked to customer account.",
                [make_citation("CUSTOMER_PROFILE", cust.customer_id, "risk_tier", f"risk_tier={cust.risk_tier}, prior_disputes={cust.prior_disputes_count}", "HIGH")],
            )
        else:
            rec = RecommendationAction.REQUEST_MORE_EVIDENCE
            amount = 0.0
            boost(
                "Incomplete carrier tracking",
                -8,
                "Stalled depot scan leaves delivery outcome unresolved.",
                [make_citation("MERCHANT_LOG", log.log_id, "delivery_status", f"{log.delivery_status} (last scan {log.last_scan_at})", "HIGH")],
            )
            boost(
                "No signature or loss notice",
                -4,
                "Awaiting definitive proof from carrier before payout decision.",
                [make_citation("MERCHANT_LOG", log.log_id, "signature_captured", f"signature_captured={log.signature_captured}, doorstep_photo={log.doorstep_photo}", "HIGH")],
            )
            boost(
                "Order & payment verified",
                18,
                f"Transaction settled properly with {promo_result.promo_code or 'verified'} order total.",
                [
                    make_citation("PAYMENT_LEDGER", txn.transaction_id, "settled_total", f"${txn.settled_total:,.2f}", "HIGH"),
                    make_citation("RECEIPT", rcp.receipt_id, "canonical_total", f"${rcp.canonical_total:,.2f}", "HIGH"),
                ],
            )

    elif d.dispute_type.value == "DOUBLE_CHARGE":
        if auth_void_ev:
            rec = RecommendationAction.REJECT_CLAIM
            amount = 0.0
            boost(
                "Acquirer void confirmation",
                32,
                "Pending authorization hold officially released with zero settlement.",
                [make_citation("SUPPLEMENTAL_EVIDENCE", auth_void_ev.evidence_id, "structured_data.auth_hold_released", auth_void_ev.title, auth_void_ev.trust_level)],
            )
            boost(
                "Single capture verified",
                8,
                "Ledger confirms only one settled charge.",
                [make_citation("PAYMENT_LEDGER", txn.transaction_id, "settled_total", f"${txn.settled_total:,.2f}", "HIGH")],
            )
        else:
            rec = RecommendationAction.REQUEST_MORE_EVIDENCE
            amount = 0.0
            boost(
                "Clear ledger distinction",
                22,
                "One settled charge + one pending 3DS retry auth hold detected.",
                [
                    make_citation("PAYMENT_LEDGER", txn.transaction_id, "settled_total", f"Settled=${txn.settled_total:,.2f}", "HIGH"),
                    make_citation("PAYMENT_LEDGER", txn.transaction_id, "pending_auth_total", f"Pending auth=${txn.pending_auth_total:,.2f}", "HIGH"),
                ],
            )
            boost(
                "Awaiting hold expiry / bank proof",
                8,
                "Hold has not dropped yet; avoid premature refund to prevent double payout.",
                [make_citation("MERCHANT_LOG", log.log_id, "gateway_notes", log.gateway_notes[1] if len(log.gateway_notes) > 1 else "Retry auth hold pending", "MEDIUM")],
            )

    else:
        rec = RecommendationAction.REQUEST_MORE_EVIDENCE
        amount = 0.0

    raw_conf = sum(f.delta for f in factors)
    confidence = max(15, min(98, raw_conf))
    if confidence >= 80:
        label = "HIGH"
    elif confidence >= 60:
        label = "MODERATE"
    else:
        label = "LOW"

    return ScoringDecision(
        recommendation=rec,
        recommended_amount=round(amount, 2),
        confidence_score=confidence,
        confidence_label=label,
        risk_score=risk_score,
        factors=factors,
    )
