from __future__ import annotations

from app.models.schemas import (
    ConflictFinding,
    EvidenceType,
    PromoVerificationResult,
    Severity,
    SourceCitation,
)
from app.services.citations import make_citation
from app.services.data_collector import CaseBundle


def detect_conflicts(bundle: CaseBundle, promo_result: PromoVerificationResult) -> list[ConflictFinding]:
    d = bundle.dispute
    txn = bundle.transaction
    rcp = bundle.receipt
    log = bundle.merchant_log
    ev_list = bundle.evidence

    conflicts: list[ConflictFinding] = []
    idx = 1

    def add(
        code: str,
        title: str,
        severity: Severity,
        source_a: str,
        source_a_value: str,
        source_b: str,
        source_b_value: str,
        description: str,
        favors: str,
        citations: list[SourceCitation],
    ) -> None:
        nonlocal idx
        conflicts.append(
            ConflictFinding(
                conflict_id=f"CNF-{d.dispute_id[-4:]}-{idx}",
                code=code,
                title=title,
                severity=severity,
                source_a=source_a,
                source_a_value=source_a_value,
                source_b=source_b,
                source_b_value=source_b_value,
                description=description,
                favors=favors,  # type: ignore[arg-type]
                citations=citations,
            )
        )
        idx += 1

    # 1. Canonical receipt vs payment ledger charge mismatch
    diff_bill_txn = round(abs(txn.settled_total - rcp.canonical_total), 2)
    if diff_bill_txn > 0.01:
        primary_entry = txn.entries[0] if txn.entries else None
        add(
            code="BILL_VS_CHARGE_MISMATCH",
            title="Charged amount exceeds verified receipt total",
            severity=Severity.HIGH,
            source_a="Itemized Receipt & POS",
            source_a_value=f"${rcp.canonical_total:,.2f}",
            source_b="Payment Ledger",
            source_b_value=f"${txn.settled_total:,.2f}",
            description=(
                f"Gateway settled ${txn.settled_total:,.2f} while canonical receipt and merchant POS show "
                f"${rcp.canonical_total:,.2f} (difference: ${diff_bill_txn:,.2f})."
            ),
            favors="CUSTOMER" if txn.settled_total > rcp.canonical_total else "MERCHANT",
            citations=[
                make_citation("RECEIPT", rcp.receipt_id, "canonical_total", f"canonical_total=${rcp.canonical_total:,.2f} (promo {rcp.promo_code_shown or 'None'})", "HIGH"),
                make_citation("MERCHANT_LOG", log.log_id, "pos_recorded_total", f"pos_recorded_total=${log.pos_recorded_total:,.2f}", "HIGH"),
                make_citation(
                    "PAYMENT_LEDGER",
                    txn.transaction_id,
                    f"entries[{primary_entry.entry_id}].amount" if primary_entry else "settled_total",
                    f"settled_total=${txn.settled_total:,.2f}" + (f" (gateway_ref={primary_entry.gateway_ref})" if primary_entry else ""),
                    "HIGH",
                ),
            ],
        )

    # 2. Customer-submitted invoice vs canonical receipt & ledger (tampering signal!)
    if rcp.customer_submitted_total is not None:
        diff_sub = round(abs(rcp.customer_submitted_total - rcp.canonical_total), 2)
        if diff_sub > 0.01:
            primary_entry = txn.entries[0] if txn.entries else None
            add(
                code="SUBMITTED_INVOICE_MISMATCH",
                title="Customer-uploaded invoice contradicts merchant ledger",
                severity=Severity.CRITICAL,
                source_a="Customer Uploaded PDF",
                source_a_value=f"${rcp.customer_submitted_total:,.2f}",
                source_b="Canonical Receipt & Payment Ledger",
                source_b_value=f"${rcp.canonical_total:,.2f}",
                description=(
                    f"Uploaded invoice claims ${rcp.customer_submitted_total:,.2f}, exceeding both the merchant POS "
                    f"and settled payment ledger (${txn.settled_total:,.2f}) by ${diff_sub:,.2f}."
                ),
                favors="FRAUD_REVIEW",
                citations=[
                    make_citation("RECEIPT", rcp.receipt_id, "customer_submitted_total", f"Uploaded PDF total=${rcp.customer_submitted_total:,.2f}", "MEDIUM"),
                    make_citation("RECEIPT", rcp.receipt_id, "canonical_total", f"Canonical receipt total=${rcp.canonical_total:,.2f}", "HIGH"),
                    make_citation(
                        "PAYMENT_LEDGER",
                        txn.transaction_id,
                        f"entries[{primary_entry.entry_id}].amount" if primary_entry else "settled_total",
                        f"Single settled capture=${txn.settled_total:,.2f}" + (f" ({primary_entry.gateway_ref})" if primary_entry else ""),
                        "HIGH",
                    ),
                    make_citation("MERCHANT_LOG", log.log_id, "pos_recorded_total", f"pos_recorded_total=${log.pos_recorded_total:,.2f}", "HIGH"),
                ],
            )

    # 3. Duplicate authorization hold vs settled charge
    auth_voided_ev = any(
        e.evidence_type == EvidenceType.BANK_SETTLEMENT_PROOF and e.structured_data.get("auth_hold_released")
        for e in ev_list
    )
    if txn.pending_auth_total > 0 and not auth_voided_ev:
        settled_entry = next((e for e in txn.entries if e.status == "SETTLED"), None)
        auth_entry = next((e for e in txn.entries if e.status == "PENDING_AUTH"), None)
        auth_citations = [
            make_citation("DISPUTE", d.dispute_id, "customer_statement", f"Customer reports duplicate charge of ${d.claimed_amount:,.2f}", "MEDIUM"),
        ]
        if settled_entry:
            auth_citations.append(
                make_citation("PAYMENT_LEDGER", txn.transaction_id, f"entries[{settled_entry.entry_id}]", f"SETTLED ${settled_entry.amount:,.2f} ({settled_entry.gateway_ref})", "HIGH")
            )
        if auth_entry:
            auth_citations.append(
                make_citation("PAYMENT_LEDGER", txn.transaction_id, f"entries[{auth_entry.entry_id}]", f"PENDING_AUTH ${auth_entry.amount:,.2f} ({auth_entry.gateway_ref}, expires {auth_entry.expires_at or 'pending'})", "HIGH")
            )
        add(
            code="DUPLICATE_AUTH_PENDING",
            title="Pending auth hold visible alongside single settled charge",
            severity=Severity.MEDIUM,
            source_a="Customer Bank View",
            source_a_value=f"2 entries (${txn.settled_total + txn.pending_auth_total:,.2f} visible)",
            source_b="Payment Ledger",
            source_b_value=f"1 settled (${txn.settled_total:,.2f}) + 1 pending hold (${txn.pending_auth_total:,.2f})",
            description=(
                "Only one charge has settled. The second entry is an unsettled authorization hold "
                "from a 3DS retry awaiting automatic expiry or acquirer void confirmation."
            ),
            favors="NEUTRAL",
            citations=auth_citations,
        )

    # 4. Promo eligibility / stacking conflict
    if promo_result.promo_found and not promo_result.is_eligible:
        failed_labels = ", ".join(c.label for c in promo_result.rule_checks if c.status == "FAIL")
        promo_citations = [
            make_citation("DISPUTE", d.dispute_id, "claimed_promo_code", f"Claimed {promo_result.promo_code} (-${promo_result.claimed_discount:,.2f})", "MEDIUM"),
            make_citation("PROMO_CATALOG", promo_result.promo_code or "UNKNOWN", "rule_checks", f"Failed rules: {failed_labels}", "HIGH"),
            make_citation("MERCHANT_LOG", log.log_id, "rejected_promo_reason", log.rejected_promo_reason or "Promo rules not satisfied", "HIGH"),
        ]
        add(
            code="PROMO_TERM_VIOLATION",
            title="Claimed promotion violates offer rules",
            severity=Severity.MEDIUM,
            source_a="Customer Claim",
            source_a_value=f"{promo_result.promo_code} (-${promo_result.claimed_discount:,.2f})",
            source_b="Promo Rules Catalog",
            source_b_value=f"Failed: {failed_labels}",
            description=f"Merchant checkout log confirms {log.rejected_promo_reason or 'promo conditions were not satisfied.'}",
            favors="MERCHANT",
            citations=promo_citations,
        )

    # 5. Partial return clawback math conflict
    if promo_result.clawback_amount > 0 and d.claimed_amount > (promo_result.recommended_refund_math or 0):
        add(
            code="REFUND_CLAWBACK_DISCREPANCY",
            title="Requested refund ignores promo minimum-spend clawback",
            severity=Severity.MEDIUM,
            source_a="Customer Request",
            source_a_value=f"${d.claimed_amount:,.2f}",
            source_b="Promo Math Verifier",
            source_b_value=f"${(promo_result.recommended_refund_math or 0):,.2f}",
            description=promo_result.math_explanation,
            favors="NEUTRAL",
            citations=[
                make_citation("DISPUTE", d.dispute_id, "claimed_amount", f"Requested refund=${d.claimed_amount:,.2f}", "MEDIUM"),
                make_citation("PROMO_CATALOG", promo_result.promo_code or "PROMO", "clawback_on_partial_return", f"Clawback=${promo_result.clawback_amount:,.2f}", "HIGH"),
                make_citation("RECEIPT", rcp.receipt_id, "line_items", f"Partial return verified; net refund=${(promo_result.recommended_refund_math or 0):,.2f}", "HIGH"),
                make_citation("MERCHANT_LOG", log.log_id, "return_inspection_status", f"return_received={log.return_received}, status={log.return_inspection_status}", "HIGH"),
            ],
        )

    # 6. Delivery proof vs Item Not Received claim (requires authentic, non-synthetic verified carrier proof)
    has_delivery_proof_ev = any(
        e.evidence_type == EvidenceType.DELIVERY_PROOF
        and e.structured_data.get("delivery_status") == "DELIVERED"
        and e.trust_level in ("HIGH", "MEDIUM")
        and not e.structured_data.get("is_synthetic", False)
        and e.structured_data.get("verification_status") != "UNVERIFIED"
        for e in ev_list
    )
    has_carrier_loss_ev = any(
        e.evidence_type == EvidenceType.CARRIER_LOSS_NOTICE and e.structured_data.get("package_lost")
        for e in ev_list
    )
    if d.dispute_type.value == "ITEM_NOT_RECEIVED":
        if has_delivery_proof_ev:
            ev_pod = next(
                e for e in ev_list
                if e.evidence_type == EvidenceType.DELIVERY_PROOF
                and e.structured_data.get("delivery_status") == "DELIVERED"
                and e.trust_level in ("HIGH", "MEDIUM")
                and not e.structured_data.get("is_synthetic", False)
                and e.structured_data.get("verification_status") != "UNVERIFIED"
            )
            signed_by = ev_pod.structured_data.get("signed_by", "recipient")
            gps_m = ev_pod.structured_data.get("gps_distance_meters", "N/A")
            add(
                code="DELIVERY_VS_INR_CONFLICT",
                title="Signed Proof of Delivery contradicts 'Item Not Received' claim",
                severity=Severity.HIGH,
                source_a="Customer Claim",
                source_a_value=f"Item not received (${d.claimed_amount:,.2f} refund requested)",
                source_b="Carrier Proof of Delivery",
                source_b_value=f"Signed by {signed_by} (GPS {gps_m}m away)",
                description=(
                    f"Supplemental carrier evidence ({ev_pod.source_name}) confirms completed delivery with signature "
                    f"and doorstep photo metadata."
                ),
                favors="MERCHANT",
                citations=[
                    make_citation("DISPUTE", d.dispute_id, "customer_statement", f"Claimed item not received (${d.claimed_amount:,.2f})", "MEDIUM"),
                    make_citation("SUPPLEMENTAL_EVIDENCE", ev_pod.evidence_id, "structured_data.delivery_status", f"DELIVERED, signed_by={signed_by}, gps_distance_meters={gps_m}", ev_pod.trust_level),
                    make_citation("MERCHANT_LOG", log.log_id, "tracking_number", f"{log.carrier or 'Carrier'} {log.tracking_number or 'N/A'}", "HIGH"),
                ],
            )
        elif has_carrier_loss_ev:
            # Corroborates customer; no conflict!
            pass
        elif log.delivery_status in ("IN_TRANSIT_DELAYED", "IN_TRANSIT"):
            add(
                code="MISSING_DELIVERY_CONFIRMATION",
                title="Carrier tracking is stalled with no delivery or loss proof",
                severity=Severity.MEDIUM,
                source_a="Customer Claim",
                source_a_value=f"Item not received (${d.claimed_amount:,.2f} requested)",
                source_b=f"Carrier Feed ({log.carrier or 'Carrier'})",
                source_b_value=f"{log.delivery_status} (last scan {log.last_scan_at[:10] if log.last_scan_at else 'unknown'})",
                description="Neither signed delivery proof nor an official carrier loss notice is on file yet.",
                favors="NEUTRAL",
                citations=[
                    make_citation("DISPUTE", d.dispute_id, "customer_statement", f"Item not received (${d.claimed_amount:,.2f})", "MEDIUM"),
                    make_citation("MERCHANT_LOG", log.log_id, "delivery_status", f"{log.carrier or 'Carrier'} {log.tracking_number or ''} status={log.delivery_status}, last_scan={log.last_scan_at}", "HIGH"),
                ],
            )

    return conflicts
