from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from app.models.schemas import (
    AssistantMessage,
    ConflictFinding,
    CustomerProfile,
    DisputeRecord,
    EvidenceItem,
    FraudSignal,
    MerchantLog,
    PromoOffer,
    PromoVerificationResult,
    ProviderMode,
    ReceiptRecord,
    RecommendationAction,
    SourceCitation,
    SuspiciousPattern,
    TransactionRecord,
)


@dataclass
class SynthesisInput:
    dispute: DisputeRecord
    customer: CustomerProfile
    transaction: TransactionRecord
    receipt: ReceiptRecord
    merchant_log: MerchantLog
    promo_offer: PromoOffer | None
    secondary_promo_offer: PromoOffer | None
    recommendation: RecommendationAction
    recommended_amount: float
    confidence_score: int
    risk_score: int
    promo_result: PromoVerificationResult
    conflicts: list[ConflictFinding]
    patterns: list[SuspiciousPattern]
    evidence: list[EvidenceItem]
    allowed_citations: list[SourceCitation] = field(default_factory=list)
    version: int = 1


@dataclass
class SynthesisOutput:
    provider_name: str
    executive_summary: str
    rationale_points: list[str]
    provider_mode: ProviderMode = "LOCAL"
    model_name: str | None = None
    project_id: str | None = None
    location: str | None = None
    fallback_used: bool = False
    fallback_reason: str | None = None
    latency_ms: int | None = None
    cited_highlights: list[SourceCitation] = field(default_factory=list)


@dataclass
class AssistantChatInput:
    dispute: DisputeRecord
    customer: CustomerProfile
    transaction: TransactionRecord
    receipt: ReceiptRecord
    merchant_log: MerchantLog
    promo_offer: PromoOffer | None
    secondary_promo_offer: PromoOffer | None
    recommendation: RecommendationAction
    recommended_amount: float
    confidence_score: int
    risk_score: int
    promo_result: PromoVerificationResult
    conflicts: list[ConflictFinding]
    patterns: list[SuspiciousPattern]
    evidence: list[EvidenceItem]
    allowed_citations: list[SourceCitation]
    messages: list[AssistantMessage]
    question: str
    fraud_signals: list[FraudSignal] = field(default_factory=list)
    related_dispute_ids: list[str] = field(default_factory=list)


@dataclass
class AssistantChatOutput:
    provider_name: str
    reply: str
    citations: list[SourceCitation]
    suggested_followups: list[str]
    provider_mode: ProviderMode = "LOCAL"
    model_name: str | None = None
    project_id: str | None = None
    location: str | None = None
    fallback_used: bool = False
    fallback_reason: str | None = None
    latency_ms: int | None = None


class AIProvider(Protocol):
    name: str

    def synthesize(self, payload: SynthesisInput) -> SynthesisOutput:
        ...

    def chat_assistant(self, payload: AssistantChatInput) -> AssistantChatOutput:
        ...
