from __future__ import annotations

from enum import Enum
from typing import Any, Literal
from pydantic import BaseModel, Field


class DisputeType(str, Enum):
    PROMO_MISMATCH = "PROMO_MISMATCH"
    ITEM_NOT_RECEIVED = "ITEM_NOT_RECEIVED"
    DOUBLE_CHARGE = "DOUBLE_CHARGE"
    SUSPECTED_FRAUD = "SUSPECTED_FRAUD"
    PARTIAL_REFUND_MATH = "PARTIAL_REFUND_MATH"


class DisputeStatus(str, Enum):
    OPEN = "OPEN"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    ESCALATED = "ESCALATED"
    NEEDS_INFO = "NEEDS_INFO"


class RecommendationAction(str, Enum):
    APPROVE_REFUND = "APPROVE_REFUND"
    PARTIAL_REFUND = "PARTIAL_REFUND"
    REJECT_CLAIM = "REJECT_CLAIM"
    REQUEST_MORE_EVIDENCE = "REQUEST_MORE_EVIDENCE"
    ESCALATE_FRAUD_REVIEW = "ESCALATE_FRAUD_REVIEW"


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class HumanDecisionType(str, Enum):
    APPROVE_RECOMMENDATION = "APPROVE_RECOMMENDATION"
    OVERRIDE_DECISION = "OVERRIDE_DECISION"
    REQUEST_MORE_INFO = "REQUEST_MORE_INFO"
    ESCALATE = "ESCALATE"


class EvidenceType(str, Enum):
    DELIVERY_PROOF = "DELIVERY_PROOF"
    CARRIER_LOSS_NOTICE = "CARRIER_LOSS_NOTICE"
    CORRECTED_RECEIPT = "CORRECTED_RECEIPT"
    MERCHANT_STATEMENT = "MERCHANT_STATEMENT"
    BANK_SETTLEMENT_PROOF = "BANK_SETTLEMENT_PROOF"
    PROMO_ADDENDUM = "PROMO_ADDENDUM"
    FRAUD_INTEL_REPORT = "FRAUD_INTEL_REPORT"


# --- Independent Source Records ---

class LineItem(BaseModel):
    sku: str
    name: str
    category: str
    quantity: int = 1
    unit_price: float
    returned: bool = False


class TransactionEntry(BaseModel):
    entry_id: str
    type: Literal["CHARGE", "AUTH_HOLD", "REFUND"]
    status: Literal["SETTLED", "PENDING_AUTH", "VOIDED", "FAILED"]
    amount: float
    currency: str = "USD"
    timestamp: str
    gateway_ref: str
    expires_at: str | None = None
    note: str = ""


class TransactionRecord(BaseModel):
    transaction_id: str
    order_id: str
    customer_id: str
    merchant_id: str
    payment_method: str
    currency: str = "USD"
    settled_total: float
    pending_auth_total: float = 0.0
    refunded_total: float = 0.0
    entries: list[TransactionEntry] = Field(default_factory=list)
    captured_promo_code: str | None = None
    captured_discount: float = 0.0


class ReceiptRecord(BaseModel):
    receipt_id: str
    order_id: str
    merchant_id: str
    merchant_name: str
    issued_at: str
    currency: str = "USD"
    line_items: list[LineItem] = Field(default_factory=list)
    subtotal: float
    promo_code_shown: str | None = None
    promo_discount_shown: float = 0.0
    tax: float = 0.0
    shipping: float = 0.0
    canonical_total: float
    customer_submitted_total: float | None = None
    document_metadata: dict[str, Any] = Field(default_factory=dict)


class PromoOffer(BaseModel):
    promo_code: str
    title: str
    description: str
    discount_type: Literal["PERCENT", "FLAT"]
    discount_value: float
    min_spend: float = 0.0
    max_discount: float | None = None
    valid_from: str
    valid_until: str
    stackable: bool = False
    first_time_only: bool = False
    eligible_merchants: list[str] = Field(default_factory=list)
    eligible_categories: list[str] = Field(default_factory=list)
    excluded_categories: list[str] = Field(default_factory=list)
    clawback_on_partial_return: bool = False
    active: bool = True


class MerchantLog(BaseModel):
    log_id: str
    order_id: str
    merchant_id: str
    merchant_name: str
    order_placed_at: str
    pos_recorded_total: float
    fulfillment_status: str
    carrier: str | None = None
    tracking_number: str | None = None
    delivery_status: str | None = None
    last_scan_at: str | None = None
    signature_captured: bool = False
    doorstep_photo: bool = False
    gps_distance_meters: int | None = None
    checkout_promo_validated: str | None = None
    rejected_promo_reason: str | None = None
    return_received: bool = False
    return_inspection_status: str | None = None
    gateway_notes: list[str] = Field(default_factory=list)
    device_signals: dict[str, Any] = Field(default_factory=dict)


class CustomerProfile(BaseModel):
    customer_id: str
    name: str
    email: str
    member_since: str
    total_orders: int
    lifetime_spend: float
    prior_disputes_count: int
    disputes_last_60_days: int
    prior_approved_disputes: int
    prior_rejected_disputes: int
    promo_redemptions_last_90_days: int
    risk_tier: Literal["LOW", "MEDIUM", "HIGH"]
    account_flags: list[str] = Field(default_factory=list)


class EvidenceItem(BaseModel):
    evidence_id: str
    dispute_id: str
    evidence_type: EvidenceType
    title: str
    source_name: str
    submitted_by: str
    submitted_at: str
    summary: str
    structured_data: dict[str, Any] = Field(default_factory=dict)
    trust_level: Literal["LOW", "MEDIUM", "HIGH"] = "HIGH"


class EvidenceTemplate(BaseModel):
    template_id: str
    applicable_dispute_ids: list[str] = Field(default_factory=list)
    label: str
    description: str
    impact_preview: str
    evidence_type: EvidenceType
    title: str
    source_name: str
    submitted_by: str
    summary: str
    structured_data: dict[str, Any] = Field(default_factory=dict)
    trust_level: Literal["LOW", "MEDIUM", "HIGH"] = "HIGH"


# --- Investigation Output Models ---

CitationSourceType = Literal[
    "DISPUTE",
    "PAYMENT_LEDGER",
    "RECEIPT",
    "PROMO_CATALOG",
    "MERCHANT_LOG",
    "CUSTOMER_PROFILE",
    "SUPPLEMENTAL_EVIDENCE",
]

EvidenceStrength = Literal["LOW", "MEDIUM", "HIGH"]


class SourceCitation(BaseModel):
    source_type: CitationSourceType
    record_id: str
    field_path: str
    excerpt: str
    evidence_strength: EvidenceStrength = "HIGH"


class PromoRuleCheck(BaseModel):
    rule_id: str
    label: str
    status: Literal["PASS", "FAIL", "WARNING", "NOT_APPLICABLE"]
    expected: str
    actual: str
    detail: str
    citations: list[SourceCitation] = Field(default_factory=list)


class PromoVerificationResult(BaseModel):
    promo_code: str | None = None
    promo_title: str | None = None
    promo_found: bool = False
    is_eligible: bool = False
    expected_discount: float = 0.0
    applied_discount: float = 0.0
    claimed_discount: float = 0.0
    clawback_amount: float = 0.0
    recommended_refund_math: float | None = None
    math_explanation: str = ""
    rule_checks: list[PromoRuleCheck] = Field(default_factory=list)


class ConflictFinding(BaseModel):
    conflict_id: str
    code: str
    title: str
    severity: Severity
    source_a: str
    source_a_value: str
    source_b: str
    source_b_value: str
    description: str
    favors: Literal["CUSTOMER", "MERCHANT", "NEUTRAL", "FRAUD_REVIEW"]
    citations: list[SourceCitation] = Field(default_factory=list)


class SuspiciousPattern(BaseModel):
    pattern_id: str
    code: str
    title: str
    severity: Severity
    score_impact: int
    source: str
    description: str
    evidence_points: list[str] = Field(default_factory=list)
    citations: list[SourceCitation] = Field(default_factory=list)


class SourceSnapshot(BaseModel):
    source_key: str
    source_label: str
    status: Literal["VERIFIED", "CONFLICT", "INCONCLUSIVE", "FLAGGED"]
    last_updated: str
    summary: str
    key_fields: dict[str, str] = Field(default_factory=dict)
    record_ids: list[str] = Field(default_factory=list)
    raw_record: dict[str, Any] | list[dict[str, Any]] | None = None


class ConfidenceFactor(BaseModel):
    factor: str
    delta: int
    direction: Literal["UP", "DOWN", "BASE"]
    reason: str
    citations: list[SourceCitation] = Field(default_factory=list)


class InvestigationDiff(BaseModel):
    previous_version: int
    new_version: int
    triggered_by: str
    previous_recommendation: RecommendationAction
    new_recommendation: RecommendationAction
    recommendation_changed: bool
    previous_confidence: int
    new_confidence: int
    confidence_delta: int
    previous_amount: float
    new_amount: float
    amount_delta: float
    resolved_conflicts: list[str] = Field(default_factory=list)
    new_conflicts: list[str] = Field(default_factory=list)
    resolved_patterns: list[str] = Field(default_factory=list)
    new_patterns: list[str] = Field(default_factory=list)
    summary: str


ProviderMode = Literal["LOCAL", "VERTEX_GEMINI", "VERTEX_GEMINI_FALLBACK"]


class ProviderTelemetry(BaseModel):
    provider_mode: ProviderMode = "LOCAL"
    provider_name: str = "local-deterministic-v1"
    model_name: str | None = None
    project_id: str | None = None
    location: str | None = None
    fallback_used: bool = False
    fallback_reason: str | None = None
    latency_ms: int | None = None
    validated_citation_count: int = 0


class InvestigationRun(BaseModel):
    run_id: str
    dispute_id: str
    version: int
    created_at: str
    triggered_by: str
    provider: str
    provider_telemetry: ProviderTelemetry = Field(default_factory=ProviderTelemetry)
    recommendation: RecommendationAction
    recommended_amount: float
    confidence_score: int = Field(ge=0, le=100)
    confidence_label: Literal["LOW", "MODERATE", "HIGH"]
    risk_score: int = Field(ge=0, le=100)
    executive_summary: str
    rationale_points: list[str] = Field(default_factory=list)
    confidence_factors: list[ConfidenceFactor] = Field(default_factory=list)
    promo_verification: PromoVerificationResult
    conflicts: list[ConflictFinding] = Field(default_factory=list)
    suspicious_patterns: list[SuspiciousPattern] = Field(default_factory=list)
    source_snapshots: list[SourceSnapshot] = Field(default_factory=list)
    evidence_ids_used: list[str] = Field(default_factory=list)
    recommendation_citations: list[SourceCitation] = Field(default_factory=list)
    diff_from_previous: InvestigationDiff | None = None


class HumanApprovalRecord(BaseModel):
    approval_id: str
    dispute_id: str
    investigation_version: int
    decision: HumanDecisionType
    final_action: RecommendationAction
    final_amount: float
    reviewer_name: str
    reviewer_role: str
    note: str
    decided_at: str


class AuditLogEntry(BaseModel):
    audit_id: str
    timestamp: str
    dispute_id: str | None = None
    event_type: Literal[
        "INVESTIGATION_RUN",
        "EVIDENCE_ADDED",
        "REASSESSMENT_TRIGGERED",
        "HUMAN_APPROVAL",
        "SYSTEM_RESET",
    ]
    actor: str
    title: str
    detail: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class DisputeRecord(BaseModel):
    dispute_id: str
    title: str
    dispute_type: DisputeType
    status: DisputeStatus
    priority: Literal["LOW", "MEDIUM", "HIGH", "URGENT"]
    opened_at: str
    updated_at: str
    order_id: str
    transaction_id: str
    receipt_id: str
    merchant_log_id: str
    customer_id: str
    merchant_id: str
    merchant_name: str
    customer_name: str
    claimed_amount: float
    currency: str = "USD"
    claimed_promo_code: str | None = None
    claimed_secondary_promo_code: str | None = None
    customer_statement: str
    merchant_initial_response: str | None = None
    tags: list[str] = Field(default_factory=list)
    latest_version: int = 0
    latest_recommendation: RecommendationAction | None = None
    latest_recommended_amount: float = 0.0
    latest_confidence: int = 0
    latest_risk_score: int = 0
    conflict_count: int = 0
    pattern_count: int = 0
    final_decision: HumanApprovalRecord | None = None


class DisputeDetailResponse(BaseModel):
    dispute: DisputeRecord
    customer: CustomerProfile
    transaction: TransactionRecord
    receipt: ReceiptRecord
    promo_offer: PromoOffer | None = None
    secondary_promo_offer: PromoOffer | None = None
    merchant_log: MerchantLog
    evidence: list[EvidenceItem] = Field(default_factory=list)
    investigations: list[InvestigationRun] = Field(default_factory=list)
    latest_investigation: InvestigationRun | None = None
    approvals: list[HumanApprovalRecord] = Field(default_factory=list)
    audit_events: list[AuditLogEntry] = Field(default_factory=list)
    evidence_templates: list[EvidenceTemplate] = Field(default_factory=list)


# --- Request Bodies ---

class AddEvidenceRequest(BaseModel):
    evidence_type: EvidenceType
    title: str = Field(min_length=3, max_length=140)
    source_name: str = Field(min_length=2, max_length=100)
    submitted_by: str = Field(default="Operations Analyst", min_length=2, max_length=80)
    summary: str = Field(min_length=5, max_length=1000)
    structured_data: dict[str, Any] = Field(default_factory=dict)
    trust_level: Literal["LOW", "MEDIUM", "HIGH"] = "HIGH"
    auto_reinvestigate: bool = True


class HumanApprovalRequest(BaseModel):
    decision: HumanDecisionType
    final_action: RecommendationAction | None = None
    final_amount: float | None = Field(default=None, ge=0)
    reviewer_name: str = Field(default="Alex Rivera", min_length=2, max_length=80)
    reviewer_role: str = Field(default="Senior Trust & Safety Analyst", min_length=2, max_length=80)
    note: str = Field(min_length=5, max_length=1000)


class DashboardSummaryResponse(BaseModel):
    kpis: dict[str, Any]
    status_breakdown: list[dict[str, Any]]
    recommendation_breakdown: list[dict[str, Any]]
    dispute_type_breakdown: list[dict[str, Any]]
    confidence_distribution: list[dict[str, Any]]
    priority_queue: list[DisputeRecord]
    recent_activity: list[AuditLogEntry]
    ai_provider_status: dict[str, Any]
