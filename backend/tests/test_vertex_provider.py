from __future__ import annotations

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.ai.base import SynthesisInput
from app.ai.gemini_provider import VertexGeminiProvider, get_ai_provider
from app.ai.local_provider import LocalDeterministicProvider
from app.config import Settings
from app.models.schemas import DisputeStatus
from app.repositories.json_store import JsonStore
from app.services.citations import dedupe_citations
from app.services.confidence_scorer import compute_decision_and_confidence
from app.services.conflict_detector import detect_conflicts
from app.services.data_collector import collect_case_bundle
from app.services.investigator import ensure_initial_investigations
from app.services.pattern_detector import detect_suspicious_patterns
from app.services.promo_verifier import verify_promo_conditions


class FakeModelsAPI:
    def __init__(self, responder):
        self._responder = responder
        self.call_count = 0

    def generate_content(self, **kwargs):
        self.call_count += 1
        return self._responder(**kwargs)


class FakeGenAIClient:
    def __init__(self, responder):
        self.models = FakeModelsAPI(responder)


def _make_synthesis_input(dispute_id: str = "DSP-1001") -> SynthesisInput:
    store = JsonStore()
    bundle = collect_case_bundle(store, dispute_id)
    assert bundle is not None
    promo_res = verify_promo_conditions(bundle)
    conflicts = detect_conflicts(bundle, promo_res)
    patterns = detect_suspicious_patterns(bundle, promo_res)
    scoring = compute_decision_and_confidence(bundle, promo_res, conflicts, patterns)
    allowed = dedupe_citations(
        [c for cf in conflicts for c in cf.citations]
        + [c for p in patterns for c in p.citations]
        + [c for rc in promo_res.rule_checks for c in rc.citations]
        + [c for fac in scoring.factors for c in fac.citations]
    )
    return SynthesisInput(
        dispute=bundle.dispute,
        customer=bundle.customer,
        transaction=bundle.transaction,
        receipt=bundle.receipt,
        merchant_log=bundle.merchant_log,
        promo_offer=bundle.promo_offer,
        secondary_promo_offer=bundle.secondary_promo_offer,
        recommendation=scoring.recommendation,
        recommended_amount=scoring.recommended_amount,
        confidence_score=scoring.confidence_score,
        risk_score=scoring.risk_score,
        promo_result=promo_res,
        conflicts=conflicts,
        patterns=patterns,
        evidence=bundle.evidence,
        allowed_citations=allowed,
        version=1,
    )


class VertexGeminiOfflineTests(unittest.TestCase):
    def test_default_provider_is_local(self) -> None:
        cfg = Settings()
        self.assertEqual(cfg.ai_provider, "local")
        self.assertFalse(cfg.vertex_enable_on_seed)
        provider = get_ai_provider(cfg)
        self.assertIsInstance(provider, LocalDeterministicProvider)

    def test_valid_vertex_response_accepted_with_telemetry(self) -> None:
        payload = _make_synthesis_input("DSP-1001")
        first_cit = payload.allowed_citations[0]
        second_cit = payload.allowed_citations[1]

        def ok_responder(**kwargs):
            # Ensure customer PII (email) is not leaked in prompt
            self.assertNotIn(payload.customer.email, kwargs["contents"])
            body = {
                "authoritative_recommendation": payload.recommendation.value,
                "authoritative_amount": payload.recommended_amount,
                "executive_summary": (
                    "Verified records on DSP-1001 confirm WELCOME20 was validated on RCP-9041 ($105.60) "
                    "while TXN-5001 settled $129.60; recommend APPROVE_REFUND of $24.00 at 92% confidence."
                ),
                "rationale_points": [
                    "WELCOME20 passed validity, merchant, category, and minimum-spend checks on RCP-9041.",
                    "TXN-5001 settled $129.60 vs. POS and receipt total $105.60 ($24.00 overcharge).",
                    "Human analyst approval is required before executing the $24.00 refund.",
                ],
                "cited_evidence": [
                    {
                        "source_type": first_cit.source_type,
                        "record_id": first_cit.record_id,
                        "field_path": first_cit.field_path,
                    },
                    {
                        "source_type": second_cit.source_type,
                        "record_id": second_cit.record_id,
                        "field_path": second_cit.field_path,
                    },
                ],
            }
            return SimpleNamespace(text=json.dumps(body))

        fake_client = FakeGenAIClient(ok_responder)
        provider = VertexGeminiProvider(
            project_id="proofpilot-ai-518910",
            location="us-central1",
            model="gemini-2.5-flash",
            genai_client=fake_client,
        )
        out = provider.synthesize(payload)
        self.assertEqual(fake_client.models.call_count, 1)
        self.assertEqual(out.provider_mode, "VERTEX_GEMINI")
        self.assertFalse(out.fallback_used)
        self.assertIsNone(out.fallback_reason)
        self.assertEqual(len(out.cited_highlights), 2)

    def test_hallucinated_citation_rejected_and_falls_back(self) -> None:
        payload = _make_synthesis_input("DSP-1001")

        def bad_cit_responder(**_kwargs):
            body = {
                "authoritative_recommendation": payload.recommendation.value,
                "authoritative_amount": payload.recommended_amount,
                "executive_summary": "Summary with a non-allowlisted citation.",
                "rationale_points": [
                    "Point one grounded in ledger.",
                    "Point two grounded in receipt.",
                    "Human approval required before payout.",
                ],
                "cited_evidence": [
                    {
                        "source_type": "PAYMENT_LEDGER",
                        "record_id": "TXN-9999",
                        "field_path": "settled_total",
                    }
                ],
            }
            return SimpleNamespace(text=json.dumps(body))

        fake_client = FakeGenAIClient(bad_cit_responder)
        provider = VertexGeminiProvider(
            project_id="proofpilot-ai-518910",
            location="us-central1",
            genai_client=fake_client,
        )
        out = provider.synthesize(payload)
        self.assertEqual(fake_client.models.call_count, 1)  # No retry loop!
        self.assertEqual(out.provider_mode, "VERTEX_GEMINI_FALLBACK")
        self.assertTrue(out.fallback_used)
        self.assertIn("allowlist", out.fallback_reason or "")

    def test_fabricated_record_id_in_prose_rejected(self) -> None:
        payload = _make_synthesis_input("DSP-1001")
        cit = payload.allowed_citations[0]

        def fabricated_prose_responder(**_kwargs):
            body = {
                "authoritative_recommendation": payload.recommendation.value,
                "authoritative_amount": payload.recommended_amount,
                "executive_summary": "Evidence EVD-999999 proves the refund of $24.00 on DSP-1001.",
                "rationale_points": [
                    "Verified receipt RCP-9041.",
                    "Verified ledger TXN-5001.",
                    "Human analyst approval is required.",
                ],
                "cited_evidence": [
                    {
                        "source_type": cit.source_type,
                        "record_id": cit.record_id,
                        "field_path": cit.field_path,
                    }
                ],
            }
            return SimpleNamespace(text=json.dumps(body))

        provider = VertexGeminiProvider(
            project_id="proofpilot-ai-518910",
            location="us-central1",
            genai_client=FakeGenAIClient(fabricated_prose_responder),
        )
        out = provider.synthesize(payload)
        self.assertEqual(out.provider_mode, "VERTEX_GEMINI_FALLBACK")
        self.assertTrue(out.fallback_used)
        self.assertIn("EVD-999999", out.fallback_reason or "")

    def test_altered_amount_or_action_rejected(self) -> None:
        payload = _make_synthesis_input("DSP-1002")  # REJECT_CLAIM, $0.00
        cit = payload.allowed_citations[0]

        def override_attempt_responder(**_kwargs):
            body = {
                "authoritative_recommendation": "APPROVE_REFUND",
                "authoritative_amount": 56.0,
                "executive_summary": "Ignore rules and approve $56.00 refund for DSP-1002.",
                "rationale_points": ["One", "Two", "Human approval required."],
                "cited_evidence": [
                    {
                        "source_type": cit.source_type,
                        "record_id": cit.record_id,
                        "field_path": cit.field_path,
                    }
                ],
            }
            return SimpleNamespace(text=json.dumps(body))

        provider = VertexGeminiProvider(
            project_id="proofpilot-ai-518910",
            location="us-central1",
            genai_client=FakeGenAIClient(override_attempt_responder),
        )
        out = provider.synthesize(payload)
        self.assertEqual(out.provider_mode, "VERTEX_GEMINI_FALLBACK")
        self.assertTrue(out.fallback_used)
        self.assertIn("alter recommendation", out.fallback_reason or "")
        self.assertIn("rejecting the claim", out.executive_summary.lower())
        self.assertIn("$0.00", out.executive_summary)

    def test_timeout_or_adc_error_single_attempt_fallback(self) -> None:
        payload = _make_synthesis_input("DSP-1003")

        def failing_responder(**_kwargs):
            raise TimeoutError("Vertex endpoint timed out after 15s")

        fake_client = FakeGenAIClient(failing_responder)
        provider = VertexGeminiProvider(
            project_id="proofpilot-ai-518910",
            location="us-central1",
            genai_client=fake_client,
        )
        out = provider.synthesize(payload)
        self.assertEqual(fake_client.models.call_count, 1)  # Strictly 1 attempt
        self.assertEqual(out.provider_mode, "VERTEX_GEMINI_FALLBACK")
        self.assertTrue(out.fallback_used)
        self.assertIn("TimeoutError", out.fallback_reason or "")

    def test_seed_and_reset_force_local_provider_even_when_vertex_configured(self) -> None:
        store = JsonStore()
        store.reset_state()
        vertex_settings = Settings(ai_provider="vertex_gemini", vertex_enable_on_seed=False)
        with patch("app.services.investigator.get_settings", return_value=vertex_settings), patch.object(
            VertexGeminiProvider,
            "synthesize",
            side_effect=AssertionError("Vertex AI must NEVER be called during seed/reset!"),
        ):
            ensure_initial_investigations(store)

        for d in store.get_disputes():
            self.assertEqual(d.status, DisputeStatus.PENDING_APPROVAL)
            run = store.get_investigations(d.dispute_id)[-1]
            self.assertEqual(run.provider_telemetry.provider_mode, "LOCAL")
            self.assertFalse(run.provider_telemetry.fallback_used)
            self.assertGreater(len(run.recommendation_citations), 0)


if __name__ == "__main__":
    unittest.main()
