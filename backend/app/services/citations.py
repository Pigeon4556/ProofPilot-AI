from __future__ import annotations

from app.models.schemas import CitationSourceType, EvidenceStrength, SourceCitation


def make_citation(
    source_type: CitationSourceType,
    record_id: str,
    field_path: str,
    excerpt: str,
    evidence_strength: EvidenceStrength = "HIGH",
) -> SourceCitation:
    return SourceCitation(
        source_type=source_type,
        record_id=record_id,
        field_path=field_path,
        excerpt=excerpt,
        evidence_strength=evidence_strength,
    )


def dedupe_citations(citations: list[SourceCitation]) -> list[SourceCitation]:
    seen: set[tuple[str, str, str]] = set()
    result: list[SourceCitation] = []
    for c in citations:
        key = (c.source_type, c.record_id, c.field_path)
        if key not in seen:
            seen.add(key)
            result.append(c)
    return result
