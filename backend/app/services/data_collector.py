from __future__ import annotations

from dataclasses import dataclass

from app.models.schemas import (
    CustomerProfile,
    DisputeRecord,
    EvidenceItem,
    MerchantLog,
    PromoOffer,
    ReceiptRecord,
    TransactionRecord,
)
from app.repositories.json_store import JsonStore


@dataclass
class CaseBundle:
    dispute: DisputeRecord
    customer: CustomerProfile
    transaction: TransactionRecord
    receipt: ReceiptRecord
    merchant_log: MerchantLog
    promo_offer: PromoOffer | None
    secondary_promo_offer: PromoOffer | None
    evidence: list[EvidenceItem]


def collect_case_bundle(store: JsonStore, dispute_id: str) -> CaseBundle | None:
    """Query each independent local JSON data source separately to assemble an investigation bundle."""
    dispute = store.get_dispute(dispute_id)
    if not dispute:
        return None

    customer = store.get_customer_profile(dispute.customer_id)
    transaction = store.get_transaction(dispute.transaction_id)
    receipt = store.get_receipt(dispute.receipt_id)
    merchant_log = store.get_merchant_log(dispute.merchant_log_id)

    if not all([customer, transaction, receipt, merchant_log]):
        raise ValueError(f"Incomplete independent data records for dispute {dispute_id}")

    promo_code = dispute.claimed_promo_code or receipt.promo_code_shown
    promo_offer = store.get_promo_offer(promo_code)
    secondary_promo_offer = store.get_promo_offer(dispute.claimed_secondary_promo_code)
    evidence = store.get_evidence(dispute_id)

    return CaseBundle(
        dispute=dispute,
        customer=customer,  # type: ignore[arg-type]
        transaction=transaction,  # type: ignore[arg-type]
        receipt=receipt,  # type: ignore[arg-type]
        merchant_log=merchant_log,  # type: ignore[arg-type]
        promo_offer=promo_offer,
        secondary_promo_offer=secondary_promo_offer,
        evidence=evidence,
    )
