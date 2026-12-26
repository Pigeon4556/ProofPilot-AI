from __future__ import annotations

from app.models.schemas import (
    EvidenceType,
    PromoVerificationResult,
    Severity,
    SourceCitation,
    SuspiciousPattern,
)
from app.services.citations import make_citation
from app.services.data_collector import CaseBundle


def detect_suspicious_patterns(
    bundle: CaseBundle,
    promo_result: PromoVerificationResult,
) -> list[SuspiciousPattern]:
    d = bundle.dispute
    c = bundle.customer
    rcp = bundle.receipt
    log = bundle.merchant_log
    ev_list = bundle.evidence

    patterns: list[SuspiciousPattern] = []
    idx = 1

    def add(
        code: str,
        title: str,
        severity: Severity,
        score_impact: int,
        source: str,
        description: str,
        evidence_points: list[str],
        citations: list[SourceCitation],
    ) -> None:
        nonlocal idx
        patterns.append(
            SuspiciousPattern(
                pattern_id=f"PAT-{d.dispute_id[-4:]}-{idx}",
                code=code,
                title=title,
                severity=severity,
                score_impact=score_impact,
                source=source,
                description=description,
                evidence_points=evidence_points,
                citations=citations,
            )
        )
        idx += 1

    # 1. PDF metadata / document tampering
    edited_sw = rcp.document_metadata.get("edited_pdf_software")
    hash_ok = rcp.document_metadata.get("hash_verified", True)
    if edited_sw or not hash_ok:
        add(
            code="DOCUMENT_TAMPERING_SIGNAL",
            title="Uploaded invoice shows editing metadata & hash mismatch",
            severity=Severity.CRITICAL,
            score_impact=40,
            source="Receipt Metadata Forensics",
            description=(
                "Customer-submitted invoice failed cryptographic checksum verification and contains "
                "post-order editing software signatures."
            ),
            evidence_points=[
                f"Editing tool signature: {edited_sw or 'Unknown'}",
                f"Document hash verified: {hash_ok}",
                f"Modified after order timestamp: {rcp.document_metadata.get('pdf_modified_after_order', False)}",
            ],
            citations=[
                make_citation("RECEIPT", rcp.receipt_id, "document_metadata.edited_pdf_software", f"edited_pdf_software={edited_sw or 'Unknown'}", "HIGH"),
                make_citation("RECEIPT", rcp.receipt_id, "document_metadata.hash_verified", f"hash_verified={hash_ok}, checksum_match={rcp.document_metadata.get('line_item_checksum_match', False)}", "HIGH"),
            ],
        )

    # 2. High dispute velocity
    if c.disputes_last_60_days >= 2 or c.prior_disputes_count >= 3:
        add(
            code="HIGH_DISPUTE_VELOCITY",
            title="Elevated repeat dispute velocity",
            severity=Severity.HIGH,
            score_impact=22,
            source="Customer Risk Profile",
            description=(
                f"Account has {c.disputes_last_60_days} dispute(s) in the last 60 days out of only "
                f"{c.total_orders} total orders ({c.prior_disputes_count} lifetime disputes)."
            ),
            evidence_points=[
                f"Member since: {c.member_since}",
                f"Prior approved: {c.prior_approved_disputes}, rejected: {c.prior_rejected_disputes}",
            ],
            citations=[
                make_citation("CUSTOMER_PROFILE", c.customer_id, "disputes_last_60_days", f"{c.disputes_last_60_days} disputes in 60d ({c.prior_disputes_count} lifetime / {c.total_orders} orders)", "HIGH"),
                make_citation("CUSTOMER_PROFILE", c.customer_id, "account_flags", f"risk_tier={c.risk_tier}, flags={c.account_flags}", "HIGH"),
            ],
        )

    # 3. Shared device cluster
    shared_accts = log.device_signals.get("shared_device_accounts", 0)
    if shared_accts >= 2:
        add(
            code="DEVICE_CLUSTER_RISK",
            title="Device fingerprint linked to multiple disputed accounts",
            severity=Severity.HIGH,
            score_impact=20,
            source="Merchant Device Signals",
            description=f"Checkout device hash is shared with {shared_accts} other accounts flagged in prior disputes.",
            evidence_points=[f"Shared accounts count: {shared_accts}"],
            citations=[
                make_citation("MERCHANT_LOG", log.log_id, "device_signals.shared_device_accounts", f"shared_device_accounts={shared_accts}", "HIGH"),
            ],
        )

    # 4. IP geolocation anomaly
    ip_km = log.device_signals.get("ip_distance_km", 0)
    if ip_km and ip_km >= 250:
        add(
            code="GEO_DISTANCE_ANOMALY",
            title="Claim IP far from billing/delivery address",
            severity=Severity.MEDIUM,
            score_impact=14,
            source="Merchant Risk Telemetry",
            description=f"Dispute submission IP originates approximately {ip_km} km from the billing address.",
            evidence_points=[f"Measured distance: {ip_km} km"],
            citations=[
                make_citation("MERCHANT_LOG", log.log_id, "device_signals.ip_distance_km", f"ip_distance_km={ip_km}", "MEDIUM"),
            ],
        )

    # 5. Repeated promo abuse / expired code stacking
    if promo_result.promo_found and not promo_result.is_eligible and c.promo_redemptions_last_90_days >= 4:
        add(
            code="PROMO_ABUSE_PATTERN",
            title="Repeated expired/stacking promo attempts",
            severity=Severity.MEDIUM,
            score_impact=16,
            source="Promo Catalog & Account History",
            description=(
                f"Account redeemed {c.promo_redemptions_last_90_days} promotions in 90 days and attempted "
                "to combine ineligible/expired offers."
            ),
            evidence_points=[
                f"Promo code claimed: {promo_result.promo_code}",
                f"Checkout note: {log.rejected_promo_reason or 'Ineligible rules'}",
            ],
            citations=[
                make_citation("CUSTOMER_PROFILE", c.customer_id, "promo_redemptions_last_90_days", f"promo_redemptions_last_90_days={c.promo_redemptions_last_90_days}", "MEDIUM"),
                make_citation("PROMO_CATALOG", promo_result.promo_code or "PROMO", "active/stackable", f"Claimed {promo_result.promo_code} violated policy", "HIGH"),
                make_citation("MERCHANT_LOG", log.log_id, "rejected_promo_reason", log.rejected_promo_reason or "Rejected at checkout", "HIGH"),
            ],
        )

    # 6. Supplemental fraud intelligence report
    for ev in ev_list:
        if ev.evidence_type == EvidenceType.FRAUD_INTEL_REPORT:
            linked = ev.structured_data.get("linked_altered_receipt_claims", 0)
            add(
                code="CONSORTIUM_FRAUD_MATCH",
                title="External consortium alert matches prior fraud ring",
                severity=Severity.CRITICAL,
                score_impact=28,
                source=ev.source_name,
                description=ev.summary,
                evidence_points=[
                    f"Linked altered-receipt claims: {linked}",
                    f"Consortium level: {ev.structured_data.get('consortium_risk_level', 'HIGH')}",
                ],
                citations=[
                    make_citation("SUPPLEMENTAL_EVIDENCE", ev.evidence_id, "structured_data", f"linked_claims={linked}, risk={ev.structured_data.get('consortium_risk_level', 'HIGH')}", ev.trust_level),
                ],
            )

    return patterns
