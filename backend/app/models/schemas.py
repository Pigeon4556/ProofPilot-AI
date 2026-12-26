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
        "EVIDENCE_CONFIRMED",
        "REASSESSMENT_TRIGGERED",
        "HUMAN_APPROVAL",
        "SYSTEM_RESET",
        "ASSISTANT_QUERY",
        "EVIDENCE_UPLOADED",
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

class ExtractedFieldItem(BaseModel):
    field_name: str
    field_label: str
    value: Any = None
    confidence: int = Field(ge=0, le=100, default=85)
    is_verified: bool = False
    source_hint: str | None = None


class ExtractedDocumentData(BaseModel):
    suggested_evidence_type: EvidenceType
    suggested_title: str
    suggested_source_name: str
    summary: str
    transaction_id: str | None = None
    tracking_number: str | None = None
    merchant_name: str | None = None
    invoice_number: str | None = None
    total_amount: float | None = None
    date: str | None = None
    delivery_confirmed: bool | None = None
    carrier_loss_confirmed: bool | None = None
    confidence_score: int = Field(ge=0, le=100, default=80)
    raw_text_snippet: str = ""
    verification_status: Literal["VERIFIED", "NEEDS_REVIEW", "UNVERIFIED"] = "NEEDS_REVIEW"
    fields: list[ExtractedFieldItem] = Field(default_factory=list)


class DocumentAnalysisResponse(BaseModel):
    upload_id: str
    dispute_id: str
    original_filename: str
    stored_filename: str
    file_size_bytes: int
    content_type: str
    sha256_checksum: str
    uploaded_at: str
    extracted_data: ExtractedDocumentData
    analyst_review_required: bool = True


class AddEvidenceRequest(BaseModel):
    evidence_type: EvidenceType
    title: str = Field(min_length=3, max_length=140)
    source_name: str = Field(min_length=2, max_length=100)
    submitted_by: str = Field(default="Operations Analyst", min_length=2, max_length=80)
    summary: str = Field(min_length=5, max_length=1000)
    structured_data: dict[str, Any] = Field(default_factory=dict)
    trust_level: Literal["LOW", "MEDIUM", "HIGH"] = "HIGH"
    auto_reinvestigate: bool = True
    upload_id: str | None = None
    original_filename: str | None = None
    sha256_checksum: str | None = None
    analyst_confirmed: bool | None = None


class HumanApprovalRequest(BaseModel):
    decision: HumanDecisionType
    final_action: RecommendationAction | None = None
    final_amount: float | None = Field(default=None, ge=0)
    reviewer_name: str = Field(default="Alex Rivera", min_length=2, max_length=80)
    reviewer_role: str = Field(default="Senior Trust & Safety Analyst", min_length=2, max_length=80)
    note: str = Field(min_length=5, max_length=1000)


# --- Multi-Turn AI Analyst Assistant Models ---

class AssistantMessage(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str
    timestamp: str | None = None
    citations: list[SourceCitation] = Field(default_factory=list)


class AssistantChatRequest(BaseModel):
    messages: list[AssistantMessage] = Field(default_factory=list)
    question: str = Field(min_length=1, max_length=1000)
    analyst_id: str | None = Field(default=None, max_length=80)


class AssistantChatResponse(BaseModel):
    dispute_id: str
    reply: str
    citations: list[SourceCitation] = Field(default_factory=list)
    suggested_followups: list[str] = Field(default_factory=list)
    provider_telemetry: ProviderTelemetry = Field(default_factory=ProviderTelemetry)
    human_approval_required: bool = True



class DashboardSummaryResponse(BaseModel):
    kpis: dict[str, Any]
    status_breakdown: list[dict[str, Any]]
    recommendation_breakdown: list[dict[str, Any]]
    dispute_type_breakdown: list[dict[str, Any]]
    confidence_distribution: list[dict[str, Any]]
    priority_queue: list[DisputeRecord]
    recent_activity: list[AuditLogEntry]
    ai_provider_status: dict[str, Any]


# --- Timeline & Investigation Version Comparison Models ---

class TimelineActorType(str, Enum):
    SYSTEM = "SYSTEM"
    ANALYST = "ANALYST"
    AI_AGENT = "AI_AGENT"
    CUSTOMER = "CUSTOMER"


class TimelineEvent(BaseModel):
    event_id: str
    dispute_id: str
    event_type: str
    timestamp: str
    title: str
    description: str
    actor: str
    actor_type: TimelineActorType = TimelineActorType.SYSTEM
    related_evidence_ids: list[str] = Field(default_factory=list)
    related_version: int | None = None
    citations: list[SourceCitation] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DisputeTimelineResponse(BaseModel):
    dispute_id: str
    total_events: int
    events: list[TimelineEvent]


class ConflictDiffItem(BaseModel):
    code: str
    title: str
    severity: str
    status: Literal["RESOLVED", "NEW", "RETAINED"]
    description: str
    citations: list[SourceCitation] = Field(default_factory=list)


class PatternDiffItem(BaseModel):
    code: str
    title: str
    severity: str
    status: Literal["RESOLVED", "NEW", "RETAINED"]
    description: str
    citations: list[SourceCitation] = Field(default_factory=list)


class EvidenceDiffItem(BaseModel):
    evidence_id: str
    title: str
    evidence_type: str
    source_name: str
    status: Literal["ADDED_IN_V2", "PRESENT_IN_BOTH", "REMOVED_IN_V2"]
    trust_level: str
    summary: str = ""


class VersionComparisonResponse(BaseModel):
    dispute_id: str
    v1_version: int
    v2_version: int
    v1_created_at: str
    v2_created_at: str
    v1_triggered_by: str
    v2_triggered_by: str
    v1_provider: str
    v2_provider: str

    # Recommendation diff
    v1_recommendation: RecommendationAction
    v2_recommendation: RecommendationAction
    recommendation_changed: bool

    # Amount diff
    v1_amount: float
    v2_amount: float
    amount_delta: float

    # Confidence diff
    v1_confidence: int
    v2_confidence: int
    confidence_delta: int
    v1_confidence_label: str
    v2_confidence_label: str

    # Risk score diff
    v1_risk_score: int
    v2_risk_score: int
    risk_score_delta: int

    # Summary
    summary: str
    reassessment_cause: str | None = None

    # Itemized Diffs
    evidence_diff: list[EvidenceDiffItem] = Field(default_factory=list)
    conflict_diff: list[ConflictDiffItem] = Field(default_factory=list)
    pattern_diff: list[PatternDiffItem] = Field(default_factory=list)

    # Citations
    v1_citations: list[SourceCitation] = Field(default_factory=list)
    v2_citations: list[SourceCitation] = Field(default_factory=list)
    new_citations: list[SourceCitation] = Field(default_factory=list)
    resolved_citations: list[SourceCitation] = Field(default_factory=list)

    # Executive summaries
    v1_summary: str
    v2_summary: str


# --- Fraud Intelligence & Cross-Dispute Pattern Models ---

class FraudSignalType(str, Enum):
    REPEAT_CLAIM_PATTERN = "REPEAT_CLAIM_PATTERN"
    PROMO_ABUSE_PATTERN = "PROMO_ABUSE_PATTERN"
    DUPLICATE_TRANSACTION = "DUPLICATE_TRANSACTION"
    SHARED_DELIVERY_ADDRESS = "SHARED_DELIVERY_ADDRESS"
    REPEATED_RECEIPT_TAMPERING = "REPEATED_RECEIPT_TAMPERING"
    DELIVERY_EVIDENCE_ANOMALY = "DELIVERY_EVIDENCE_ANOMALY"
    CROSS_ACCOUNT_PATTERN = "CROSS_ACCOUNT_PATTERN"


class SignalReviewStatus(str, Enum):
    PENDING_REVIEW = "PENDING_REVIEW"
    INVESTIGATING = "INVESTIGATING"
    CONFIRMED_LEAD = "CONFIRMED_LEAD"
    DISMISSED_FALSE_POSITIVE = "DISMISSED_FALSE_POSITIVE"


class FraudSignal(BaseModel):
    signal_id: str
    signal_type: FraudSignalType
    severity: Severity
    title: str
    description: str
    affected_dispute_ids: list[str] = Field(default_factory=list)
    affected_customer_ids: list[str] = Field(default_factory=list)
    related_evidence_ids: list[str] = Field(default_factory=list)
    citations: list[SourceCitation] = Field(default_factory=list)
    detection_rule: str
    detected_at: str
    confidence_score: int = Field(ge=0, le=100, default=85)
    explanation: str
    review_status: SignalReviewStatus = SignalReviewStatus.PENDING_REVIEW
    reviewer_notes: str | None = None
    shared_indicators: dict[str, Any] = Field(default_factory=dict)


class FraudIntelligenceOverviewResponse(BaseModel):
    total_disputes_analyzed: int
    total_signals_detected: int
    high_priority_signals_count: int
    signal_type_breakdown: dict[str, int] = Field(default_factory=dict)
    severity_breakdown: dict[str, int] = Field(default_factory=dict)
    review_status_breakdown: dict[str, int] = Field(default_factory=dict)
    affected_disputes_count: int
    signals: list[FraudSignal] = Field(default_factory=list)


class RelatedDisputeItem(BaseModel):
    dispute_id: str
    title: str
    dispute_type: DisputeType
    status: DisputeStatus
    claimed_amount: float
    customer_id: str
    customer_name: str
    merchant_name: str
    opened_at: str


class RelatedDisputesResponse(BaseModel):
    dispute_id: str
    related_dispute_ids: list[str] = Field(default_factory=list)
    signals: list[FraudSignal] = Field(default_factory=list)
    dispute_summaries: list[RelatedDisputeItem] = Field(default_factory=list)


class UpdateSignalStatusRequest(BaseModel):
    review_status: SignalReviewStatus
    reviewer_notes: str | None = None


