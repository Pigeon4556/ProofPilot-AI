from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from app.models.schemas import (
    ConflictFinding,
    CustomerProfile,
    DisputeRecord,
    EvidenceItem,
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


class AIProvider(Protocol):
    name: str

    def synthesize(self, payload: SynthesisInput) -> SynthesisOutput:
        ...
