export type DisputeType =
  | 'PROMO_MISMATCH'
  | 'ITEM_NOT_RECEIVED'
  | 'DOUBLE_CHARGE'
  | 'SUSPECTED_FRAUD'
  | 'PARTIAL_REFUND_MATH'

export type DisputeStatus =
  | 'OPEN'
  | 'PENDING_APPROVAL'
  | 'APPROVED'
  | 'REJECTED'
  | 'ESCALATED'
  | 'NEEDS_INFO'

export type RecommendationAction =
  | 'APPROVE_REFUND'
  | 'PARTIAL_REFUND'
  | 'REJECT_CLAIM'
  | 'REQUEST_MORE_EVIDENCE'
  | 'ESCALATE_FRAUD_REVIEW'

export type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'

export type HumanDecisionType =
  | 'APPROVE_RECOMMENDATION'
  | 'OVERRIDE_DECISION'
  | 'REQUEST_MORE_INFO'
  | 'ESCALATE'

export type EvidenceType =
  | 'DELIVERY_PROOF'
  | 'CARRIER_LOSS_NOTICE'
  | 'CORRECTED_RECEIPT'
  | 'MERCHANT_STATEMENT'
  | 'BANK_SETTLEMENT_PROOF'
  | 'PROMO_ADDENDUM'
  | 'FRAUD_INTEL_REPORT'

export interface LineItem {
  sku: string
  name: string
  category: string
  quantity: number
  unit_price: number
  returned: boolean
}

export interface TransactionEntry {
  entry_id: string
  type: 'CHARGE' | 'AUTH_HOLD' | 'REFUND'
  status: 'SETTLED' | 'PENDING_AUTH' | 'VOIDED' | 'FAILED'
  amount: number
  currency: string
  timestamp: string
  gateway_ref: string
  expires_at?: string | null
  note: string
}

export interface TransactionRecord {
  transaction_id: string
  order_id: string
  customer_id: string
  merchant_id: string
  payment_method: string
  currency: string
  settled_total: number
  pending_auth_total: number
  refunded_total: number
  entries: TransactionEntry[]
  captured_promo_code?: string | null
  captured_discount: number
}

export interface ReceiptRecord {
  receipt_id: string
  order_id: string
  merchant_id: string
  merchant_name: string
  issued_at: string
  currency: string
  line_items: LineItem[]
  subtotal: number
  promo_code_shown?: string | null
  promo_discount_shown: number
  tax: number
  shipping: number
  canonical_total: number
  customer_submitted_total?: number | null
  document_metadata: Record<string, unknown>
}

export interface PromoOffer {
  promo_code: string
  title: string
  description: string
  discount_type: 'PERCENT' | 'FLAT'
  discount_value: number
  min_spend: number
  max_discount?: number | null
  valid_from: string
  valid_until: string
  stackable: boolean
  first_time_only: boolean
  eligible_merchants: string[]
  eligible_categories: string[]
  excluded_categories: string[]
  clawback_on_partial_return: boolean
  active: boolean
}

export interface MerchantLog {
  log_id: string
  order_id: string
  merchant_id: string
  merchant_name: string
  order_placed_at: string
  pos_recorded_total: number
  fulfillment_status: string
  carrier?: string | null
  tracking_number?: string | null
  delivery_status?: string | null
  last_scan_at?: string | null
  signature_captured: boolean
  doorstep_photo: boolean
  gps_distance_meters?: number | null
  checkout_promo_validated?: string | null
  rejected_promo_reason?: string | null
  return_received: boolean
  return_inspection_status?: string | null
  gateway_notes: string[]
  device_signals: Record<string, unknown>
}

export interface CustomerProfile {
  customer_id: string
  name: string
  email: string
  member_since: string
  total_orders: number
  lifetime_spend: number
  prior_disputes_count: number
  disputes_last_60_days: number
  prior_approved_disputes: number
  prior_rejected_disputes: number
  promo_redemptions_last_90_days: number
  risk_tier: 'LOW' | 'MEDIUM' | 'HIGH'
  account_flags: string[]
}

export interface EvidenceItem {
  evidence_id: string
  dispute_id: string
  evidence_type: EvidenceType
  title: string
  source_name: string
  submitted_by: string
  submitted_at: string
  summary: string
  structured_data: Record<string, unknown>
  trust_level: 'LOW' | 'MEDIUM' | 'HIGH'
}

export interface EvidenceTemplate {
  template_id: string
  applicable_dispute_ids: string[]
  label: string
  description: string
  impact_preview: string
  evidence_type: EvidenceType
  title: string
  source_name: string
  submitted_by: string
  summary: string
  structured_data: Record<string, unknown>
  trust_level: 'LOW' | 'MEDIUM' | 'HIGH'
}

export type CitationSourceType =
  | 'DISPUTE'
  | 'PAYMENT_LEDGER'
  | 'RECEIPT'
  | 'PROMO_CATALOG'
  | 'MERCHANT_LOG'
  | 'CUSTOMER_PROFILE'
  | 'SUPPLEMENTAL_EVIDENCE'

export type EvidenceStrength = 'LOW' | 'MEDIUM' | 'HIGH'

export interface SourceCitation {
  source_type: CitationSourceType
  record_id: string
  field_path: string
  excerpt: string
  evidence_strength: EvidenceStrength
}

export interface PromoRuleCheck {
  rule_id: string
  label: string
  status: 'PASS' | 'FAIL' | 'WARNING' | 'NOT_APPLICABLE'
  expected: string
  actual: string
  detail: string
  citations: SourceCitation[]
}

export interface PromoVerificationResult {
  promo_code?: string | null
  promo_title?: string | null
  promo_found: boolean
  is_eligible: boolean
  expected_discount: number
  applied_discount: number
  claimed_discount: number
  clawback_amount: number
  recommended_refund_math?: number | null
  math_explanation: string
  rule_checks: PromoRuleCheck[]
}

export interface ConflictFinding {
  conflict_id: string
  code: string
  title: string
  severity: Severity
  source_a: string
  source_a_value: string
  source_b: string
  source_b_value: string
  description: string
  favors: 'CUSTOMER' | 'MERCHANT' | 'NEUTRAL' | 'FRAUD_REVIEW'
  citations: SourceCitation[]
}

export interface SuspiciousPattern {
  pattern_id: string
  code: string
  title: string
  severity: Severity
  score_impact: number
  source: string
  description: string
  evidence_points: string[]
  citations: SourceCitation[]
}

export interface SourceSnapshot {
  source_key: string
  source_label: string
  status: 'VERIFIED' | 'CONFLICT' | 'INCONCLUSIVE' | 'FLAGGED'
  last_updated: string
  summary: string
  key_fields: Record<string, string>
  record_ids: string[]
  raw_record?: Record<string, unknown> | Record<string, unknown>[] | null
}

export interface ConfidenceFactor {
  factor: string
  delta: number
  direction: 'UP' | 'DOWN' | 'BASE'
  reason: string
  citations: SourceCitation[]
}

export interface InvestigationDiff {
  previous_version: number
  new_version: number
  triggered_by: string
  previous_recommendation: RecommendationAction
  new_recommendation: RecommendationAction
  recommendation_changed: boolean
  previous_confidence: number
  new_confidence: number
  confidence_delta: number
  previous_amount: number
  new_amount: number
  amount_delta: number
  resolved_conflicts: string[]
  new_conflicts: string[]
  resolved_patterns: string[]
  new_patterns: string[]
  summary: string
}

export type ProviderMode = 'LOCAL' | 'VERTEX_GEMINI' | 'VERTEX_GEMINI_FALLBACK'

export interface ProviderTelemetry {
  provider_mode: ProviderMode
  provider_name: string
  model_name?: string | null
  project_id?: string | null
  location?: string | null
  fallback_used: boolean
  fallback_reason?: string | null
  latency_ms?: number | null
  validated_citation_count: number
}

export interface InvestigationRun {
  run_id: string
  dispute_id: string
  version: number
  created_at: string
  triggered_by: string
  provider: string
  provider_telemetry?: ProviderTelemetry
  recommendation: RecommendationAction
  recommended_amount: number
  confidence_score: number
  confidence_label: 'LOW' | 'MODERATE' | 'HIGH'
  risk_score: number
  executive_summary: string
  rationale_points: string[]
  confidence_factors: ConfidenceFactor[]
  promo_verification: PromoVerificationResult
  conflicts: ConflictFinding[]
  suspicious_patterns: SuspiciousPattern[]
  source_snapshots: SourceSnapshot[]
  evidence_ids_used: string[]
  recommendation_citations: SourceCitation[]
  diff_from_previous?: InvestigationDiff | null
}

export interface HumanApprovalRecord {
  approval_id: string
  dispute_id: string
  investigation_version: number
  decision: HumanDecisionType
  final_action: RecommendationAction
  final_amount: number
  reviewer_name: string
  reviewer_role: string
  note: string
  decided_at: string
}

export interface AuditLogEntry {
  audit_id: string
  timestamp: string
  dispute_id?: string | null
  event_type:
    | 'INVESTIGATION_RUN'
    | 'EVIDENCE_ADDED'
    | 'REASSESSMENT_TRIGGERED'
    | 'HUMAN_APPROVAL'
    | 'SYSTEM_RESET'
  actor: string
  title: string
  detail: string
  metadata: Record<string, unknown>
}

export interface DisputeRecord {
  dispute_id: string
  title: string
  dispute_type: DisputeType
  status: DisputeStatus
  priority: 'LOW' | 'MEDIUM' | 'HIGH' | 'URGENT'
  opened_at: string
  updated_at: string
  order_id: string
  transaction_id: string
  receipt_id: string
  merchant_log_id: string
  customer_id: string
  merchant_id: string
  merchant_name: string
  customer_name: string
  claimed_amount: number
  currency: string
  claimed_promo_code?: string | null
  claimed_secondary_promo_code?: string | null
  customer_statement: string
  merchant_initial_response?: string | null
  tags: string[]
  latest_version: number
  latest_recommendation?: RecommendationAction | null
  latest_recommended_amount: number
  latest_confidence: number
  latest_risk_score: number
  conflict_count: number
  pattern_count: number
  final_decision?: HumanApprovalRecord | null
}

export interface DisputeDetailResponse {
  dispute: DisputeRecord
  customer: CustomerProfile
  transaction: TransactionRecord
  receipt: ReceiptRecord
  promo_offer?: PromoOffer | null
  secondary_promo_offer?: PromoOffer | null
  merchant_log: MerchantLog
  evidence: EvidenceItem[]
  investigations: InvestigationRun[]
  latest_investigation?: InvestigationRun | null
  approvals: HumanApprovalRecord[]
  audit_events: AuditLogEntry[]
  evidence_templates: EvidenceTemplate[]
}

export interface DashboardSummaryResponse {
  kpis: {
    total_disputes: number
    pending_approval: number
    avg_confidence: number
    total_conflicts: number
    suspicious_signals: number
    total_claimed_amount: number
    recommended_payout_total: number
    prevented_exposure: number
    reassessments_completed: number
    independent_sources: number
  }
  status_breakdown: { name: string; value: number }[]
  recommendation_breakdown: { name: string; value: number }[]
  dispute_type_breakdown: { name: string; value: number }[]
  confidence_distribution: { bucket: string; count: number }[]
  priority_queue: DisputeRecord[]
  recent_activity: AuditLogEntry[]
  ai_provider_status: {
    configured_provider?: string
    active_provider: string
    mode: string
    project_id?: string | null
    location?: string | null
    model_name?: string
    auth_method?: string
    fallback_to_local?: boolean
    vertex_enable_on_seed?: boolean
    vertex_configured?: boolean
  }
}

export interface SourceInventoryItem {
  id: string
  name: string
  file: string
  record_count: number
  description: string
  mode: string
  status: string
}

export interface SourcesResponse {
  sources: SourceInventoryItem[]
  promo_offers: PromoOffer[]
  transactions: TransactionRecord[]
  receipts: ReceiptRecord[]
  customer_profiles: CustomerProfile[]
  merchant_logs: MerchantLog[]
}

export interface AssistantMessage {
  role: 'user' | 'assistant' | 'system'
  content: string
  timestamp?: string | null
  citations?: SourceCitation[]
}

export interface AssistantChatRequest {
  messages: AssistantMessage[]
  question: string
  analyst_id?: string | null
}

export interface AssistantChatResponse {
  dispute_id: string
  reply: string
  citations: SourceCitation[]
  suggested_followups: string[]
  provider_telemetry: ProviderTelemetry
  human_approval_required: boolean
}

export interface ExtractedFieldItem {
  field_name: string
  field_label: string
  value?: unknown
  confidence: number
  is_verified: boolean
  source_hint?: string | null
}

export interface ExtractedDocumentData {
  suggested_evidence_type: EvidenceType
  suggested_title: string
  suggested_source_name: string
  summary: string
  transaction_id?: string | null
  tracking_number?: string | null
  merchant_name?: string | null
  invoice_number?: string | null
  total_amount?: number | null
  date?: string | null
  delivery_confirmed?: boolean | null
  carrier_loss_confirmed?: boolean | null
  confidence_score: number
  raw_text_snippet: string
  verification_status: 'VERIFIED' | 'NEEDS_REVIEW' | 'UNVERIFIED'
  fields: ExtractedFieldItem[]
}

export interface DocumentAnalysisResponse {
  upload_id: string
  dispute_id: string
  original_filename: string
  stored_filename: string
  file_size_bytes: number
  content_type: string
  sha256_checksum: string
  uploaded_at: string
  extracted_data: ExtractedDocumentData
  analyst_review_required: boolean
}

// --- Timeline & Version History Types ---

export type TimelineActorType = 'SYSTEM' | 'ANALYST' | 'AI_AGENT' | 'CUSTOMER'

export interface TimelineEvent {
  event_id: string
  dispute_id: string
  event_type: string
  timestamp: string
  title: string
  description: string
  actor: string
  actor_type: TimelineActorType
  related_evidence_ids: string[]
  related_version?: number | null
  citations: SourceCitation[]
  metadata: Record<string, unknown>
}

export interface DisputeTimelineResponse {
  dispute_id: string
  total_events: number
  events: TimelineEvent[]
}

export interface ConflictDiffItem {
  code: string
  title: string
  severity: Severity
  status: 'RESOLVED' | 'NEW' | 'RETAINED'
  description: string
  citations: SourceCitation[]
}

export interface PatternDiffItem {
  code: string
  title: string
  severity: Severity
  status: 'RESOLVED' | 'NEW' | 'RETAINED'
  description: string
  citations: SourceCitation[]
}

export interface EvidenceDiffItem {
  evidence_id: string
  title: string
  evidence_type: string
  source_name: string
  status: 'ADDED_IN_V2' | 'PRESENT_IN_BOTH' | 'REMOVED_IN_V2'
  trust_level: string
  summary: string
}

export interface VersionComparisonResponse {
  dispute_id: string
  v1_version: number
  v2_version: number
  v1_created_at: string
  v2_created_at: string
  v1_triggered_by: string
  v2_triggered_by: string
  v1_provider: string
  v2_provider: string
  v1_recommendation: RecommendationAction
  v2_recommendation: RecommendationAction
  recommendation_changed: boolean
  v1_amount: number
  v2_amount: number
  amount_delta: number
  v1_confidence: number
  v2_confidence: number
  confidence_delta: number
  v1_confidence_label: string
  v2_confidence_label: string
  v1_risk_score: number
  v2_risk_score: number
  risk_score_delta: number
  summary: string
  reassessment_cause?: string | null
  evidence_diff: EvidenceDiffItem[]
  conflict_diff: ConflictDiffItem[]
  pattern_diff: PatternDiffItem[]
  v1_citations: SourceCitation[]
  v2_citations: SourceCitation[]
  new_citations: SourceCitation[]
  resolved_citations: SourceCitation[]
  v1_summary: string
  v2_summary: string
}

// --- Fraud Intelligence & Cross-Dispute Pattern Types ---

export type FraudSignalType =
  | 'REPEAT_CLAIM_PATTERN'
  | 'PROMO_ABUSE_PATTERN'
  | 'DUPLICATE_TRANSACTION'
  | 'SHARED_DELIVERY_ADDRESS'
  | 'REPEATED_RECEIPT_TAMPERING'
  | 'DELIVERY_EVIDENCE_ANOMALY'
  | 'CROSS_ACCOUNT_PATTERN'

export type SignalReviewStatus =
  | 'PENDING_REVIEW'
  | 'INVESTIGATING'
  | 'CONFIRMED_LEAD'
  | 'DISMISSED_FALSE_POSITIVE'

export interface FraudSignal {
  signal_id: string
  signal_type: FraudSignalType
  severity: Severity
  title: string
  description: string
  affected_dispute_ids: string[]
  affected_customer_ids: string[]
  related_evidence_ids: string[]
  citations: SourceCitation[]
  detection_rule: string
  detected_at: string
  confidence_score: number
  explanation: string
  review_status: SignalReviewStatus
  reviewer_notes?: string | null
  shared_indicators: Record<string, unknown>
}

export interface FraudIntelligenceOverviewResponse {
  total_disputes_analyzed: number
  total_signals_detected: number
  high_priority_signals_count: number
  signal_type_breakdown: Record<string, number>
  severity_breakdown: Record<string, number>
  review_status_breakdown: Record<string, number>
  affected_disputes_count: number
  signals: FraudSignal[]
}

export interface RelatedDisputeItem {
  dispute_id: string
  title: string
  dispute_type: DisputeType
  status: DisputeStatus
  claimed_amount: number
  customer_id: string
  customer_name: string
  merchant_name: string
  opened_at: string
}

export interface RelatedDisputesResponse {
  dispute_id: string
  related_dispute_ids: string[]
  signals: FraudSignal[]
  dispute_summaries: RelatedDisputeItem[]
}

export interface UpdateSignalStatusRequest {
  review_status: SignalReviewStatus
  reviewer_notes?: string | null
}


