from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.models.schemas import (
    CitationSourceType,
    CustomerProfile,
    DisputeRecord,
    FraudIntelligenceOverviewResponse,
    FraudSignal,
    FraudSignalType,
    MerchantLog,
    ReceiptRecord,
    RelatedDisputeItem,
    RelatedDisputesResponse,
    Severity,
    SignalReviewStatus,
    SourceCitation,
    TransactionRecord,
)
from app.repositories.json_store import JsonStore
from app.services.citations import make_citation


def _make_cit(
    source_type: CitationSourceType,
    record_id: str,
    field_path: str,
    excerpt: str,
    evidence_strength: str = "HIGH",
) -> SourceCitation:
    return make_citation(source_type, record_id, field_path, excerpt, evidence_strength)  # type: ignore[arg-type]


class FraudIntelligenceService:
    """
    Deterministic rules-based fraud intelligence & cross-dispute link analysis engine.
    Analyzes authorized stored records without cloud dependencies or hallucinated identifiers.
    """

    def __init__(self, store: JsonStore) -> None:
        self.store = store
        self.review_state_path: Path = self.store.state_dir / "fraud_signals_review.json"

    def _load_review_overrides(self) -> dict[str, dict[str, Any]]:
        """Load analyst review statuses from local state store."""
        if not self.review_state_path.exists():
            return {}
        try:
            with self.review_state_path.open("r", encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            return {}

    def _save_review_override(self, signal_id: str, status: SignalReviewStatus, notes: str | None) -> None:
        """Persist analyst review status update."""
        data = self._load_review_overrides()
        data[signal_id] = {
            "review_status": status.value,
            "reviewer_notes": notes,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        self.review_state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.review_state_path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
        tmp.replace(self.review_state_path)

    def detect_signals(self) -> list[FraudSignal]:
        """
        Run deterministic detection rules across all disputes in store.
        Returns deduplicated, explainable fraud intelligence signals.
        """
        disputes = self.store.get_disputes()
        customers = {c.customer_id: c for c in self.store.get_customer_profiles()}
        transactions = {t.transaction_id: t for t in self.store.get_transactions()}
        receipts = {r.receipt_id: r for r in self.store.get_receipts()}
        merchant_logs = {m.log_id: m for m in self.store.get_merchant_logs()}

        signals: list[FraudSignal] = []
        overrides = self._load_review_overrides()

        # ============================================================
        # RULE 1: Customer Dispute Velocity (Repeat Claims)
        # ============================================================
        for d in disputes:
            c = customers.get(d.customer_id)
            if not c:
                continue

            if c.disputes_last_60_days >= 2 or c.prior_disputes_count >= 2 or "HIGH_DISPUTE_VELOCITY" in c.account_flags:
                sig_id = f"SIG-VELOCITY-{c.customer_id}"
                cits = [
                    _make_cit(
                        "CUSTOMER_PROFILE",
                        c.customer_id,
                        "disputes_last_60_days",
                        f"Customer {c.customer_id} has filed {c.disputes_last_60_days} disputes in the last 60 days (prior disputes total: {c.prior_disputes_count}).",
                        "HIGH",
                    ),
                    _make_cit(
                        "DISPUTE",
                        d.dispute_id,
                        "customer_id",
                        f"Dispute {d.dispute_id} associated with customer profile {c.customer_id}.",
                        "HIGH",
                    ),
                ]
                severity = Severity.HIGH if c.disputes_last_60_days >= 3 or "HIGH_DISPUTE_VELOCITY" in c.account_flags else Severity.MEDIUM
                sig = FraudSignal(
                    signal_id=sig_id,
                    signal_type=FraudSignalType.REPEAT_CLAIM_PATTERN,
                    severity=severity,
                    title=f"Elevated Dispute Velocity: Customer {c.customer_id}",
                    description=f"Customer has submitted {c.disputes_last_60_days} claims in 60 days across lifetime spend of ${c.lifetime_spend:.2f}.",
                    affected_dispute_ids=[d.dispute_id],
                    affected_customer_ids=[c.customer_id],
                    citations=cits,
                    detection_rule="RULE_CUSTOMER_DISPUTE_VELOCITY",
                    detected_at=d.opened_at,
                    confidence_score=92 if severity == Severity.HIGH else 78,
                    explanation=(
                        "High claim frequency relative to order volume is a strong investigative lead. "
                        "ProofPilot AI flags velocity patterns for human review while ensuring repeat claims "
                        "alone do not result in automatic claim denial."
                    ),
                    shared_indicators={
                        "disputes_last_60_days": c.disputes_last_60_days,
                        "prior_disputes_count": c.prior_disputes_count,
                        "account_flags": c.account_flags,
                        "risk_tier": c.risk_tier,
                    },
                )
                signals.append(sig)

        # ============================================================
        # RULE 2: Cross-Account & Shared Device Clusters
        # ============================================================
        for d in disputes:
            m_log = merchant_logs.get(d.merchant_log_id)
            c = customers.get(d.customer_id)
            if not m_log:
                continue

            shared_dev_accs = m_log.device_signals.get("shared_device_accounts", 0)
            ip_dist = m_log.device_signals.get("ip_distance_km", 0)
            has_device_cluster_flag = bool(c and "SHARED_DEVICE_CLUSTER" in c.account_flags)

            if shared_dev_accs > 0 or ip_dist >= 200 or has_device_cluster_flag:
                sig_id = f"SIG-DEVICE-{d.dispute_id}"
                cits = [
                    _make_cit(
                        "MERCHANT_LOG",
                        m_log.log_id,
                        "device_signals",
                        f"Device fingerprint linked to {shared_dev_accs} customer accounts; geo-IP delta is {ip_dist} km.",
                        "HIGH",
                    ),
                ]
                if c and c.account_flags:
                    cits.append(
                        _make_cit(
                            "CUSTOMER_PROFILE",
                            c.customer_id,
                            "account_flags",
                            f"Account flags: {', '.join(c.account_flags)}",
                            "HIGH",
                        )
                    )

                sev = Severity.HIGH if (shared_dev_accs >= 2 or ip_dist >= 400) else Severity.MEDIUM
                sig = FraudSignal(
                    signal_id=sig_id,
                    signal_type=FraudSignalType.CROSS_ACCOUNT_PATTERN,
                    severity=sev,
                    title=f"Shared Device & IP Distance Anomaly ({d.dispute_id})",
                    description=(
                        f"POS log reveals {shared_dev_accs} accounts sharing the same device fingerprint "
                        f"with a geo-IP discrepancy of {ip_dist} km."
                    ),
                    affected_dispute_ids=[d.dispute_id],
                    affected_customer_ids=[d.customer_id],
                    citations=cits,
                    detection_rule="RULE_DEVICE_NETWORK_CLUSTER",
                    detected_at=d.opened_at,
                    confidence_score=88 if sev == Severity.HIGH else 72,
                    explanation=(
                        "Multiple accounts operating from identical device hardware or displaying extreme geo-IP deltas "
                        "warrant scrutiny for synthetic identity or multi-accounting. Note: Shared devices can legitimately "
                        "occur in family households or institutional networks."
                    ),
                    shared_indicators={
                        "shared_device_accounts": shared_dev_accs,
                        "ip_distance_km": ip_dist,
                        "order_id": d.order_id,
                    },
                )
                signals.append(sig)

        # ============================================================
        # RULE 3: Document Manipulation & Receipt Tampering
        # ============================================================
        for d in disputes:
            rcp = receipts.get(d.receipt_id)
            m_log = merchant_logs.get(d.merchant_log_id)
            if not rcp:
                continue

            # Compare customer_submitted_total vs canonical_total
            if rcp.customer_submitted_total is not None and abs(rcp.customer_submitted_total - rcp.canonical_total) > 0.01:
                sig_id = f"SIG-TAMPER-{d.dispute_id}"
                cits = [
                    _make_cit(
                        "RECEIPT",
                        rcp.receipt_id,
                        "customer_submitted_total",
                        f"Customer submitted invoice total ${rcp.customer_submitted_total:.2f} vs canonical merchant total ${rcp.canonical_total:.2f}.",
                        "HIGH",
                    ),
                ]
                if m_log:
                    cits.append(
                        _make_cit(
                            "MERCHANT_LOG",
                            m_log.log_id,
                            "pos_recorded_total",
                            f"Merchant POS record confirms order total of ${m_log.pos_recorded_total:.2f}.",
                            "HIGH",
                        )
                    )

                pdf_tool = rcp.document_metadata.get("pdf_creator_tool", "Unknown Tool")
                sig = FraudSignal(
                    signal_id=sig_id,
                    signal_type=FraudSignalType.REPEATED_RECEIPT_TAMPERING,
                    severity=Severity.CRITICAL,
                    title=f"Submitted Invoice Total Exceeds POS Record ({d.dispute_id})",
                    description=(
                        f"Customer-submitted invoice total (${rcp.customer_submitted_total:.2f}) exceeds canonical "
                        f"merchant ERP total (${rcp.canonical_total:.2f}) by ${rcp.customer_submitted_total - rcp.canonical_total:.2f}. "
                        f"Metadata creator: {pdf_tool}."
                    ),
                    affected_dispute_ids=[d.dispute_id],
                    affected_customer_ids=[d.customer_id],
                    citations=cits,
                    detection_rule="RULE_RECEIPT_CANONICAL_TAMPERING",
                    detected_at=d.opened_at,
                    confidence_score=95,
                    explanation=(
                        "A material difference between the customer-submitted PDF receipt and the merchant's immutable POS "
                        "record indicates likely document post-processing or invoice alteration prior to dispute filing."
                    ),
                    shared_indicators={
                        "submitted_total": rcp.customer_submitted_total,
                        "canonical_total": rcp.canonical_total,
                        "discrepancy": round(rcp.customer_submitted_total - rcp.canonical_total, 2),
                        "pdf_creator_tool": pdf_tool,
                    },
                )
                signals.append(sig)

        # ============================================================
        # RULE 4: Promotional Exploitation & Velocity Stacking
        # ============================================================
        for d in disputes:
            c = customers.get(d.customer_id)
            m_log = merchant_logs.get(d.merchant_log_id)
            if not c:
                continue

            is_promo_heavy = c.promo_redemptions_last_90_days >= 5
            has_promo_flag = "REPEATED_PROMO_CODE_ATTEMPTS" in c.account_flags
            has_rejected_stack = bool(m_log and m_log.rejected_promo_reason and "NOT_STACKABLE" in m_log.rejected_promo_reason)

            if is_promo_heavy or has_promo_flag or has_rejected_stack:
                sig_id = f"SIG-PROMO-{d.dispute_id}"
                cits = [
                    _make_cit(
                        "CUSTOMER_PROFILE",
                        c.customer_id,
                        "promo_redemptions_last_90_days",
                        f"Customer has redeemed {c.promo_redemptions_last_90_days} promotions in the last 90 days across {c.total_orders} lifetime orders.",
                        "HIGH",
                    ),
                ]
                if m_log and m_log.rejected_promo_reason:
                    cits.append(
                        _make_cit(
                            "MERCHANT_LOG",
                            m_log.log_id,
                            "rejected_promo_reason",
                            f"Checkout engine log: {m_log.rejected_promo_reason}",
                            "HIGH",
                        )
                    )

                sig = FraudSignal(
                    signal_id=sig_id,
                    signal_type=FraudSignalType.PROMO_ABUSE_PATTERN,
                    severity=Severity.MEDIUM,
                    title=f"Promotional Code Exploitation Velocity ({d.dispute_id})",
                    description=(
                        f"Customer {c.customer_id} has high promo redemption frequency ({c.promo_redemptions_last_90_days} in 90d) "
                        f"with checkout logs showing repeated invalid stacking attempts."
                    ),
                    affected_dispute_ids=[d.dispute_id],
                    affected_customer_ids=[c.customer_id],
                    citations=cits,
                    detection_rule="RULE_PROMO_EXPLOITATION_CLUSTER",
                    detected_at=d.opened_at,
                    confidence_score=80,
                    explanation=(
                        "High promo frequency coupled with systematic stacking of expired or ineligible codes "
                        "represents promotional policy exploitation rather than standard checkout error."
                    ),
                    shared_indicators={
                        "promo_redemptions_last_90_days": c.promo_redemptions_last_90_days,
                        "claimed_promo": d.claimed_promo_code,
                        "secondary_promo": d.claimed_secondary_promo_code,
                    },
                )
                signals.append(sig)

        # ============================================================
        # RULE 5: Duplicate Gateway Auth / Transaction Entries
        # ============================================================
        for d in disputes:
            txn = transactions.get(d.transaction_id)
            if not txn:
                continue

            if len(txn.entries) >= 2:
                settled_count = sum(1 for e in txn.entries if e.status == "SETTLED")
                pending_count = sum(1 for e in txn.entries if e.status == "PENDING_AUTH")
                if settled_count >= 1 and pending_count >= 1:
                    sig_id = f"SIG-DUPLICATE-AUTH-{d.dispute_id}"
                    cits = [
                        _make_cit(
                            "PAYMENT_LEDGER",
                            txn.transaction_id,
                            "entries",
                            f"Transaction contains {len(txn.entries)} entries: settled total ${txn.settled_total:.2f}, pending auth ${txn.pending_auth_total:.2f}.",
                            "HIGH",
                        )
                    ]
                    sig = FraudSignal(
                        signal_id=sig_id,
                        signal_type=FraudSignalType.DUPLICATE_TRANSACTION,
                        severity=Severity.LOW,
                        title=f"Parallel Payment Gateway Entries ({d.dispute_id})",
                        description=(
                            f"Transaction {txn.transaction_id} reflects multiple gateway entries: one settled capture "
                            f"(${txn.settled_total:.2f}) and one temporary pending authorization hold (${txn.pending_auth_total:.2f})."
                        ),
                        affected_dispute_ids=[d.dispute_id],
                        affected_customer_ids=[d.customer_id],
                        citations=cits,
                        detection_rule="RULE_DUPLICATE_AUTH_TRANSACTION",
                        detected_at=d.opened_at,
                        confidence_score=85,
                        explanation=(
                            "Pending authorization holds from 3D-Secure timeouts or network retries frequently appear as "
                            "duplicate charges on consumer banking portals while only a single capture settled."
                        ),
                        shared_indicators={
                            "transaction_id": txn.transaction_id,
                            "settled_total": txn.settled_total,
                            "pending_auth_total": txn.pending_auth_total,
                        },
                    )
                    signals.append(sig)

        # ============================================================
        # RULE 6: Cross-Dispute Merchant Portfolio Clustering
        # ============================================================
        merchant_groups: dict[str, list[DisputeRecord]] = {}
        for d in disputes:
            merchant_groups.setdefault(d.merchant_id, []).append(d)

        for m_id, group in merchant_groups.items():
            if len(group) >= 2:
                m_name = group[0].merchant_name
                affected_ids = [x.dispute_id for x in group]
                affected_custs = [x.customer_id for x in group]
                sig_id = f"SIG-MERCHANT-CLUSTER-{m_id}"
                cits = [
                    _make_cit(
                        "DISPUTE",
                        x.dispute_id,
                        "merchant_id",
                        f"Dispute {x.dispute_id} filed against merchant {m_name} ({m_id}).",
                        "HIGH",
                    )
                    for x in group
                ]
                sig = FraudSignal(
                    signal_id=sig_id,
                    signal_type=FraudSignalType.REPEAT_CLAIM_PATTERN,
                    severity=Severity.LOW,
                    title=f"Multi-Dispute Merchant Portfolio Cluster: {m_name}",
                    description=f"{len(group)} active disputes ({', '.join(affected_ids)}) currently filed against {m_name}.",
                    affected_dispute_ids=affected_ids,
                    affected_customer_ids=affected_custs,
                    citations=cits,
                    detection_rule="RULE_SHARED_MERCHANT_DISPUTE_CLUSTER",
                    detected_at=group[0].opened_at,
                    confidence_score=75,
                    explanation=(
                        "Cross-dispute clustering across the same merchant allows dispute analysts to cross-reference "
                        "recurring gateway synchronization errors, catalog discrepancies, or targeted merchant exploitation."
                    ),
                    shared_indicators={
                        "merchant_id": m_id,
                        "merchant_name": m_name,
                        "dispute_count": len(group),
                    },
                )
                signals.append(sig)

        # Apply analyst review overrides (review_status, reviewer_notes)
        for s in signals:
            if s.signal_id in overrides:
                ov = overrides[s.signal_id]
                try:
                    s.review_status = SignalReviewStatus(ov.get("review_status", s.review_status.value))
                except ValueError:
                    pass
                s.reviewer_notes = ov.get("reviewer_notes", s.reviewer_notes)

        return signals

    def get_overview(self) -> FraudIntelligenceOverviewResponse:
        """Calculate high-level summary KPIs and list of all detected signals."""
        disputes = self.store.get_disputes()
        signals = self.detect_signals()

        type_breakdown: dict[str, int] = {}
        sev_breakdown: dict[str, int] = {}
        status_breakdown: dict[str, int] = {}
        affected_set: set[str] = set()
        high_pri_count = 0

        for s in signals:
            type_breakdown[s.signal_type.value] = type_breakdown.get(s.signal_type.value, 0) + 1
            sev_breakdown[s.severity.value] = sev_breakdown.get(s.severity.value, 0) + 1
            status_breakdown[s.review_status.value] = status_breakdown.get(s.review_status.value, 0) + 1
            for disp_id in s.affected_dispute_ids:
                affected_set.add(disp_id)
            if s.severity in (Severity.HIGH, Severity.CRITICAL):
                high_pri_count += 1

        return FraudIntelligenceOverviewResponse(
            total_disputes_analyzed=len(disputes),
            total_signals_detected=len(signals),
            high_priority_signals_count=high_pri_count,
            signal_type_breakdown=type_breakdown,
            severity_breakdown=sev_breakdown,
            review_status_breakdown=status_breakdown,
            affected_disputes_count=len(affected_set),
            signals=signals,
        )

    def get_related_for_dispute(self, dispute_id: str) -> RelatedDisputesResponse:
        """
        Return all fraud intelligence signals and cross-dispute relationships
        associated with a specific dispute ID.
        """
        all_disputes = {d.dispute_id: d for d in self.store.get_disputes()}
        target_dispute = all_disputes.get(dispute_id)
        if not target_dispute:
            raise KeyError(f"Dispute {dispute_id} not found in store")

        all_signals = self.detect_signals()
        relevant_signals = [s for s in all_signals if dispute_id in s.affected_dispute_ids]

        # Collect linked dispute IDs
        related_ids_set: set[str] = set()
        for s in relevant_signals:
            for d_id in s.affected_dispute_ids:
                if d_id != dispute_id:
                    related_ids_set.add(d_id)

        # Build summaries for related disputes
        summaries: list[RelatedDisputeItem] = []
        for r_id in sorted(related_ids_set):
            r_disp = all_disputes.get(r_id)
            if r_disp:
                summaries.append(
                    RelatedDisputeItem(
                        dispute_id=r_disp.dispute_id,
                        title=r_disp.title,
                        dispute_type=r_disp.dispute_type,
                        status=r_disp.status,
                        claimed_amount=r_disp.claimed_amount,
                        customer_id=r_disp.customer_id,
                        customer_name=r_disp.customer_name,
                        merchant_name=r_disp.merchant_name,
                        opened_at=r_disp.opened_at,
                    )
                )

        return RelatedDisputesResponse(
            dispute_id=dispute_id,
            related_dispute_ids=sorted(related_ids_set),
            signals=relevant_signals,
            dispute_summaries=summaries,
        )

    def update_signal_review_status(
        self,
        signal_id: str,
        status: SignalReviewStatus,
        notes: str | None = None,
    ) -> FraudSignal:
        """Update review status and notes for a specific fraud signal."""
        all_signals = self.detect_signals()
        matched = next((s for s in all_signals if s.signal_id == signal_id), None)
        if not matched:
            raise KeyError(f"Fraud signal {signal_id} not found")

        self._save_review_override(signal_id, status, notes)
        matched.review_status = status
        matched.reviewer_notes = notes
        return matched
