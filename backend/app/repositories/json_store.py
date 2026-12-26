from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from app.config import Settings, get_settings
from app.models.schemas import (
    AuditLogEntry,
    CustomerProfile,
    DisputeRecord,
    EvidenceItem,
    EvidenceTemplate,
    HumanApprovalRecord,
    InvestigationRun,
    MerchantLog,
    PromoOffer,
    ReceiptRecord,
    TransactionRecord,
)


class JsonStore:
    """Thread-safe local JSON repository with immutable seed sources and mutable runtime state."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.seed_dir: Path = self.settings.seed_dir
        self.state_dir: Path = self.settings.state_dir
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    # --- Low-level helpers ---

    def _read_json(self, path: Path, default: Any = None) -> Any:
        import time
        if not path.exists():
            return default if default is not None else []
        max_retries = 5
        for attempt in range(max_retries):
            try:
                with path.open("r", encoding="utf-8") as fh:
                    return json.load(fh)
            except (PermissionError, json.JSONDecodeError):
                if attempt == max_retries - 1:
                    raise
                time.sleep(0.05)

    def _write_json_atomic(self, path: Path, payload: Any) -> None:
        import os
        import time
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(f".tmp.{os.getpid()}.{time.time_ns()}")
        with tmp_path.open("w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
        
        # On Windows, background readers or file locks can momentarily conflict with replace(); retry briefly
        max_retries = 5
        for attempt in range(max_retries):
            try:
                tmp_path.replace(path)
                return
            except PermissionError:
                if attempt == max_retries - 1:
                    raise
                time.sleep(0.05)

    # --- Independent read-only seed sources ---

    def get_transactions(self) -> list[TransactionRecord]:
        raw = self._read_json(self.seed_dir / "transactions.json", [])
        return [TransactionRecord.model_validate(item) for item in raw]

    def get_transaction(self, transaction_id: str) -> TransactionRecord | None:
        return next((t for t in self.get_transactions() if t.transaction_id == transaction_id), None)

    def get_receipts(self) -> list[ReceiptRecord]:
        raw = self._read_json(self.seed_dir / "receipts.json", [])
        return [ReceiptRecord.model_validate(item) for item in raw]

    def get_receipt(self, receipt_id: str) -> ReceiptRecord | None:
        return next((r for r in self.get_receipts() if r.receipt_id == receipt_id), None)

    def get_promo_offers(self) -> list[PromoOffer]:
        raw = self._read_json(self.seed_dir / "promo_offers.json", [])
        return [PromoOffer.model_validate(item) for item in raw]

    def get_promo_offer(self, promo_code: str | None) -> PromoOffer | None:
        if not promo_code:
            return None
        code_upper = promo_code.strip().upper()
        return next((p for p in self.get_promo_offers() if p.promo_code.upper() == code_upper), None)

    def get_merchant_logs(self) -> list[MerchantLog]:
        raw = self._read_json(self.seed_dir / "merchant_logs.json", [])
        return [MerchantLog.model_validate(item) for item in raw]

    def get_merchant_log(self, log_id: str) -> MerchantLog | None:
        return next((m for m in self.get_merchant_logs() if m.log_id == log_id), None)

    def get_customer_profiles(self) -> list[CustomerProfile]:
        raw = self._read_json(self.seed_dir / "customer_profiles.json", [])
        return [CustomerProfile.model_validate(item) for item in raw]

    def get_customer_profile(self, customer_id: str) -> CustomerProfile | None:
        return next((c for c in self.get_customer_profiles() if c.customer_id == customer_id), None)

    def get_evidence_templates(self, dispute_id: str | None = None) -> list[EvidenceTemplate]:
        raw = self._read_json(self.seed_dir / "evidence_templates.json", [])
        templates = [EvidenceTemplate.model_validate(item) for item in raw]
        if dispute_id:
            return [
                t
                for t in templates
                if not t.applicable_dispute_ids or dispute_id in t.applicable_dispute_ids
            ]
        return templates

    # --- Mutable runtime state ---

    def _state_path(self, filename: str) -> Path:
        return self.state_dir / filename

    def get_disputes(self) -> list[DisputeRecord]:
        with self._lock:
            path = self._state_path("disputes.json")
            if not path.exists():
                seed_data = self._read_json(self.seed_dir / "disputes.json", [])
                self._write_json_atomic(path, seed_data)
            raw = self._read_json(path, [])
            return [DisputeRecord.model_validate(item) for item in raw]

    def get_dispute(self, dispute_id: str) -> DisputeRecord | None:
        return next((d for d in self.get_disputes() if d.dispute_id == dispute_id), None)

    def save_dispute(self, dispute: DisputeRecord) -> None:
        with self._lock:
            disputes = self.get_disputes()
            updated = False
            for idx, existing in enumerate(disputes):
                if existing.dispute_id == dispute.dispute_id:
                    disputes[idx] = dispute
                    updated = True
                    break
            if not updated:
                disputes.append(dispute)
            self._write_json_atomic(
                self._state_path("disputes.json"),
                [d.model_dump(mode="json") for d in disputes],
            )

    def get_evidence(self, dispute_id: str | None = None) -> list[EvidenceItem]:
        with self._lock:
            raw = self._read_json(self._state_path("evidence.json"), [])
            items = [EvidenceItem.model_validate(item) for item in raw]
            if dispute_id:
                return [e for e in items if e.dispute_id == dispute_id]
            return items

    def add_evidence(self, item: EvidenceItem) -> None:
        with self._lock:
            items = self.get_evidence()
            items.append(item)
            self._write_json_atomic(
                self._state_path("evidence.json"),
                [e.model_dump(mode="json") for e in items],
            )

    def get_investigations(self, dispute_id: str | None = None) -> list[InvestigationRun]:
        with self._lock:
            raw = self._read_json(self._state_path("investigations.json"), [])
            runs = [InvestigationRun.model_validate(item) for item in raw]
            if dispute_id:
                return sorted([r for r in runs if r.dispute_id == dispute_id], key=lambda x: x.version)
            return runs

    def add_investigation(self, run: InvestigationRun) -> None:
        with self._lock:
            runs = self.get_investigations()
            runs.append(run)
            self._write_json_atomic(
                self._state_path("investigations.json"),
                [r.model_dump(mode="json") for r in runs],
            )

    def get_approvals(self, dispute_id: str | None = None) -> list[HumanApprovalRecord]:
        with self._lock:
            raw = self._read_json(self._state_path("approvals.json"), [])
            records = [HumanApprovalRecord.model_validate(item) for item in raw]
            if dispute_id:
                return [a for a in records if a.dispute_id == dispute_id]
            return records

    def add_approval(self, approval: HumanApprovalRecord) -> None:
        with self._lock:
            records = self.get_approvals()
            records.append(approval)
            self._write_json_atomic(
                self._state_path("approvals.json"),
                [a.model_dump(mode="json") for a in records],
            )

    def get_audit_logs(self, dispute_id: str | None = None) -> list[AuditLogEntry]:
        with self._lock:
            raw = self._read_json(self._state_path("audit_log.json"), [])
            entries = [AuditLogEntry.model_validate(item) for item in raw]
            if dispute_id:
                entries = [e for e in entries if e.dispute_id == dispute_id]
            return sorted(entries, key=lambda x: x.timestamp, reverse=True)

    def add_audit_log(self, entry: AuditLogEntry) -> None:
        with self._lock:
            raw = self._read_json(self._state_path("audit_log.json"), [])
            raw.append(entry.model_dump(mode="json"))
            self._write_json_atomic(self._state_path("audit_log.json"), raw)

    def reset_state(self) -> None:
        import time
        with self._lock:
            for filename in ["disputes.json", "evidence.json", "investigations.json", "approvals.json", "audit_log.json"]:
                path = self._state_path(filename)
                if path.exists():
                    for attempt in range(5):
                        try:
                            path.unlink(missing_ok=True)
                            break
                        except PermissionError:
                            if attempt == 4:
                                break
                            time.sleep(0.05)
            seed_data = self._read_json(self.seed_dir / "disputes.json", [])
            self._write_json_atomic(self._state_path("disputes.json"), seed_data)

    def get_source_inventory(self) -> list[dict[str, Any]]:
        sources = [
            ("disputes", "Case Intake Registry", "disputes.json", len(self.get_disputes()), "Active customer-merchant dispute claims"),
            ("transactions", "Payment Ledger Gateway", "transactions.json", len(self.get_transactions()), "Independent settled charges, pending auth holds, and refunds"),
            ("receipts", "Itemized Receipts & Invoices", "receipts.json", len(self.get_receipts()), "Line-item bills, promo lines, taxes, and PDF metadata"),
            ("promo_offers", "Promotional Rules Catalog", "promo_offers.json", len(self.get_promo_offers()), "Eligibility conditions, min spend, caps, stacking & clawback rules"),
            ("merchant_logs", "Merchant Fulfillment & POS Logs", "merchant_logs.json", len(self.get_merchant_logs()), "POS totals, carrier scans, signatures, GPS & device signals"),
            ("customer_profiles", "Customer Risk & History Store", "customer_profiles.json", len(self.get_customer_profiles()), "Account tenure, dispute velocity, prior outcomes & risk flags"),
        ]
        return [
            {
                "id": sid,
                "name": name,
                "file": filename,
                "record_count": count,
                "description": desc,
                "mode": "LOCAL_JSON_SEED",
                "status": "CONNECTED",
            }
            for sid, name, filename, count, desc in sources
        ]
