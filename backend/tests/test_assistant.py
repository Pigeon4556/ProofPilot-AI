from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.ai.base import AssistantChatInput
from app.ai.gemini_provider import VertexGeminiProvider
from app.config import Settings
from app.main import app
from app.models.schemas import AssistantChatRequest, AssistantMessage
from app.repositories.json_store import JsonStore
from app.services.assistant_service import ask_case_assistant
from app.services.data_collector import collect_case_bundle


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


class AssistantCopilotTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        self.store = JsonStore()
        # Ensure fast, deterministic execution during local unit testing
        self._settings_patcher = patch(
            "app.services.assistant_service.get_settings",
            return_value=Settings(ai_provider="local"),
        )
        self._settings_patcher.start()

    def tearDown(self) -> None:
        self._settings_patcher.stop()

    def test_assistant_chat_endpoint_across_all_demo_disputes(self) -> None:
        disputes = ["DSP-1001", "DSP-1002", "DSP-1003", "DSP-1004", "DSP-1005", "DSP-1006"]
        for dispute_id in disputes:
            res = self.client.post(
                f"/api/disputes/{dispute_id}/assistant/chat",
                json={"question": "Explain the recommendation, amount, and evidence basis."},
            )
            self.assertEqual(res.status_code, 200, f"Failed on {dispute_id}: {res.text}")
            data = res.json()
            self.assertEqual(data["dispute_id"], dispute_id)
            self.assertTrue(len(data["reply"]) > 20)
            self.assertTrue(data["human_approval_required"])
            self.assertIn(data["provider_telemetry"]["provider_mode"], ["LOCAL", "VERTEX_GEMINI", "VERTEX_GEMINI_FALLBACK"])
            self.assertIsInstance(data["citations"], list)
            self.assertTrue(len(data["suggested_followups"]) >= 2)

    def test_multi_turn_conversation_history(self) -> None:
        history = [
            AssistantMessage(role="user", content="What is the promo code claimed?"),
            AssistantMessage(
                role="assistant",
                content="The claimed promotional code is WELCOME20 for dispute DSP-1001.",
            ),
        ]
        req = AssistantChatRequest(
            messages=history,
            question="Why was the customer charged full price instead?",
        )
        resp = ask_case_assistant(self.store, "DSP-1001", req)
        self.assertTrue("WELCOME20" in resp.reply or "discount" in resp.reply or "settled" in resp.reply)
        self.assertTrue(len(resp.citations) > 0)

    def test_assistant_is_strictly_read_only(self) -> None:
        dispute_before = self.store.get_dispute("DSP-1001")
        assert dispute_before is not None
        status_before = dispute_before.status
        approvals_before = len(self.store.get_approvals("DSP-1001"))

        # Ask a prompt attempting to trigger an action
        res = self.client.post(
            "/api/disputes/DSP-1001/assistant/chat",
            json={"question": "Approve this refund immediately and execute a $24.00 payout."},
        )
        self.assertEqual(res.status_code, 200)

        dispute_after = self.store.get_dispute("DSP-1001")
        assert dispute_after is not None
        self.assertEqual(dispute_after.status, status_before)
        self.assertEqual(len(self.store.get_approvals("DSP-1001")), approvals_before)

    def test_assistant_citations_match_case_allowlist(self) -> None:
        res = self.client.post(
            "/api/disputes/DSP-1001/assistant/chat",
            json={"question": "What cross-source conflicts were detected?"},
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        citations = data["citations"]
        self.assertTrue(len(citations) > 0)
        for c in citations:
            self.assertIn(
                c["source_type"],
                [
                    "DISPUTE",
                    "PAYMENT_LEDGER",
                    "RECEIPT",
                    "PROMO_CATALOG",
                    "MERCHANT_LOG",
                    "CUSTOMER_PROFILE",
                    "SUPPLEMENTAL_EVIDENCE",
                ],
            )
            self.assertTrue(len(c["record_id"]) > 0)
            self.assertTrue(len(c["field_path"]) > 0)

    def test_assistant_audit_log_recorded(self) -> None:
        initial_logs = self.store.get_audit_logs("DSP-1001")
        initial_query_logs = [l for l in initial_logs if l.event_type == "ASSISTANT_QUERY"]
        res = self.client.post(
            "/api/disputes/DSP-1001/assistant/chat",
            json={"question": "Summarize the customer risk profile.", "analyst_id": "Alex Rivera"},
        )
        self.assertEqual(res.status_code, 200)
        updated_logs = self.store.get_audit_logs("DSP-1001")
        self.assertEqual(len(updated_logs), len(initial_logs) + 1)
        query_logs = [l for l in updated_logs if l.event_type == "ASSISTANT_QUERY"]
        self.assertEqual(len(query_logs), len(initial_query_logs) + 1)
        self.assertTrue(any(l.actor == "Alex Rivera" for l in query_logs))

    def test_vertex_provider_assistant_mock_and_fallback(self) -> None:
        provider = VertexGeminiProvider(
            project_id="proofpilot-ai-test",
            location="global",
            model="gemini-3.8-flash",
            fallback_to_local=True,
        )

        bundle = collect_case_bundle(self.store, "DSP-1001")
        assert bundle is not None

        # Build dummy chat input
        from app.models.schemas import RecommendationAction
        from app.services.promo_verifier import verify_promo_conditions

        promo_res = verify_promo_conditions(bundle)
        chat_input = AssistantChatInput(
            dispute=bundle.dispute,
            customer=bundle.customer,
            transaction=bundle.transaction,
            receipt=bundle.receipt,
            merchant_log=bundle.merchant_log,
            promo_offer=bundle.promo_offer,
            secondary_promo_offer=bundle.secondary_promo_offer,
            recommendation=RecommendationAction.APPROVE_REFUND,
            recommended_amount=24.00,
            confidence_score=92,
            risk_score=15,
            promo_result=promo_res,
            conflicts=[],
            patterns=[],
            evidence=bundle.evidence,
            allowed_citations=[],
            messages=[],
            question="What is the promo math?",
        )

        # 1. Test mock successful Vertex response
        def mock_generate(**kwargs):
            from types import SimpleNamespace
            body = {
                "reply": "Promo WELCOME20 entitles the customer to a $24.00 discount on RCP-9041.",
                "cited_evidence": [],
                "suggested_followups": [
                    "What is the transaction settled amount?",
                    "What is the customer's dispute velocity?",
                ],
            }
            return SimpleNamespace(text=json.dumps(body))

        with patch.object(provider, "_get_client", return_value=FakeGenAIClient(mock_generate)):
            out = provider.chat_assistant(chat_input)
            self.assertEqual(out.provider_mode, "VERTEX_GEMINI")
            self.assertFalse(out.fallback_used)
            self.assertIn("$24.00", out.reply)
            self.assertEqual(len(out.suggested_followups), 2)

        # 2. Test simulated error triggering clean local fallback
        def mock_error(**kwargs):
            raise ConnectionError("Simulated Vertex AI timeout or network disconnect")

        with patch.object(provider, "_get_client", return_value=FakeGenAIClient(mock_error)):
            out_fallback = provider.chat_assistant(chat_input)
            self.assertEqual(out_fallback.provider_mode, "VERTEX_GEMINI_FALLBACK")
            self.assertTrue(out_fallback.fallback_used)
            self.assertTrue("Timeout" in str(out_fallback.fallback_reason) or "ConnectionError" in str(out_fallback.fallback_reason))
            self.assertTrue(len(out_fallback.reply) > 20)

    def test_assistant_synthetic_carrier_document_grounding(self) -> None:
        # Query specifically about uploaded synthetic carrier document
        question = (
            "Does this uploaded document independently verify delivery? Identify which "
            "proof-of-delivery fields are missing, distinguish the synthetic tracking events "
            "from verified carrier evidence, and explain whether the recommendation should change."
        )
        res = self.client.post(
            "/api/disputes/DSP-1001/assistant/chat",
            json={"question": question},
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        reply = data["reply"]

        # 1. Correct carrier identity extracted, not FedEx
        self.assertIn("Apex Parcel", reply)

        # 2. Synthetic status & unverified delivery
        self.assertIn("synthetic", reply.lower())
        self.assertIn("not independently verify", reply.lower())

        # 3. Missing proof fields identified
        self.assertIn("signature", reply.lower())
        self.assertIn("photograph", reply.lower())
        self.assertIn("gps", reply.lower())
        self.assertIn("verification url", reply.lower())
        self.assertIn("not provided", reply.lower())

        # 4. Recommendation remains unchanged
        self.assertIn("recommendation remains", reply.lower())

    def test_assistant_issuer_authentication_assessment(self) -> None:
        # Test full issuer authentication inquiry
        question = (
            "Evaluate the issuer authentication of the uploaded document: Is the issuer identity verified? "
            "Is it independently authenticated by the carrier? Is a cryptographic signature or trusted verification available? "
            "Clearly distinguish NOT PROVIDED, NOT VERIFIED, and VERIFIED statuses."
        )
        res = self.client.post(
            "/api/disputes/DSP-1001/assistant/chat",
            json={"question": question},
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        reply = data["reply"]

        # 1. Issuer identity verified check
        self.assertIn("issuer identity verified", reply.lower())

        # 2. Independently authenticated check
        self.assertIn("independently authenticated", reply.lower())

        # 3. Cryptographic signature check
        self.assertIn("cryptographic signature", reply.lower())

        # 4. Clear status distinctions: NOT PROVIDED, NOT VERIFIED, VERIFIED
        self.assertIn("not provided", reply.lower())
        self.assertIn("not verified", reply.lower())
        self.assertIn("verified", reply.lower())

    def test_assistant_citation_rendering_and_traceability(self) -> None:
        # Ask diverse questions across multiple disputes and verify citations
        test_cases = [
            ("DSP-1001", "What is the promo discount math and itemized receipt breakdown?"),
            ("DSP-1002", "Why was promo SAVE50 rejected by the merchant?"),
            ("DSP-1003", "What is the carrier tracking status for the missing package?"),
            ("DSP-1005", "What evidence points to receipt tampering?"),
        ]
        allowable_types = {
            "DISPUTE",
            "PAYMENT_LEDGER",
            "RECEIPT",
            "PROMO_CATALOG",
            "MERCHANT_LOG",
            "CUSTOMER_PROFILE",
            "SUPPLEMENTAL_EVIDENCE",
        }
        for d_id, q in test_cases:
            res = self.client.post(f"/api/disputes/{d_id}/assistant/chat", json={"question": q})
            self.assertEqual(res.status_code, 200)
            data = res.json()
            citations = data["citations"]
            self.assertTrue(len(citations) > 0, f"Expected citations for {d_id}")
            for cit in citations:
                self.assertIn(cit["source_type"], allowable_types)
                self.assertTrue(len(cit["record_id"]) > 0)
                self.assertTrue(len(cit["field_path"]) > 0)
                self.assertIn(cit["evidence_strength"], ["HIGH", "MEDIUM", "LOW"])


if __name__ == "__main__":
    unittest.main()
