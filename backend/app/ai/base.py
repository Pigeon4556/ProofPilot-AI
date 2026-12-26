from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from app.models.schemas import (
    ConflictFinding,
    CustomerProfile,
    DisputeRecord,
    EvidenceItem,
    PromoVerificationResult,
    RecommendationAction,
    SuspiciousPattern,
)


@dataclass
class SynthesisInput:
    dispute: DisputeRecord
    customer: CustomerProfile
    recommendation: RecommendationAction
    recommended_amount: float
    confidence_score: int
    risk_score: int
    promo_result: PromoVerificationResult
    conflicts: list[ConflictFinding]
    patterns: list[SuspiciousPattern]
    evidence: list[EvidenceItem]
    version: int


@dataclass
class SynthesisOutput:
    provider_name: str
    executive_summary: str
    rationale_points: list[str]


class AIProvider(Protocol):
    name: str

    def synthesize(self, payload: SynthesisInput) -> SynthesisOutput:
        ...
