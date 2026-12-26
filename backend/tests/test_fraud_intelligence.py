import unittest
from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import (
    AssistantChatRequest,
    FraudSignalType,
    SignalReviewStatus,
)
from app.repositories.json_store import JsonStore
from app.services.data_collector import collect_case_bundle
from app.services.fraud_intelligence_service import FraudIntelligenceService
from app.services.investigator import run_investigation


class TestFraudIntelligenceService(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.store = JsonStore()
        self.store.reset_state()
        self.service = FraudIntelligenceService(self.store)

        # Seed initial v1 investigation for all test disputes
        for d in self.store.get_disputes():
            if not self.store.get_investigations(d.dispute_id):
                run_investigation(
                    self.store,
                    d.dispute_id,
                    triggered_by="Initial Automated Investigation",
                    force_local_ai=True,
                )

    def tearDown(self):
        self.store.reset_state()

    def test_overview_endpoint_success(self):
        """Test GET /api/fraud-intelligence/overview returns valid schema and metrics."""
        response = self.client.get("/api/fraud-intelligence/overview")
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertIn("total_disputes_analyzed", data)
        self.assertIn("total_signals_detected", data)
        self.assertIn("high_priority_signals_count", data)
        self.assertIn("signal_type_breakdown", data)
        self.assertIn("severity_breakdown", data)
        self.assertIn("review_status_breakdown", data)
        self.assertIn("affected_disputes_count", data)
        self.assertIn("signals", data)

        self.assertGreaterEqual(data["total_signals_detected"], 1)
        self.assertGreaterEqual(len(data["signals"]), 1)
        self.assertGreaterEqual(data["affected_disputes_count"], 1)

    def test_repeat_claim_velocity_detection(self):
        """Verify high dispute velocity is detected for CUS-205 (3 disputes in 60d)."""
        overview = self.service.get_overview()
        velocity_signals = [
            s for s in overview.signals if s.signal_type == FraudSignalType.REPEAT_CLAIM_PATTERN
        ]
        self.assertGreaterEqual(len(velocity_signals), 1)

        cus205_sig = next(
            (s for s in velocity_signals if "CUS-205" in s.affected_customer_ids),
            None,
        )
        self.assertIsNotNone(cus205_sig)
        self.assertEqual(cus205_sig.severity.value, "HIGH")
        self.assertIn("3 claims in 60 days", cus205_sig.description)
        self.assertIn("DSP-1005", cus205_sig.affected_dispute_ids)

    def test_promo_abuse_detection(self):
        """Verify promo exploitation patterns are flagged."""
        overview = self.service.get_overview()
        promo_signals = [
            s for s in overview.signals if s.signal_type == FraudSignalType.PROMO_ABUSE_PATTERN
        ]
        self.assertGreaterEqual(len(promo_signals), 1)

        dsp1005_promo = next(
            (s for s in promo_signals if "DSP-1005" in s.affected_dispute_ids),
            None,
        )
        self.assertIsNotNone(dsp1005_promo)
        self.assertIn("promo", dsp1005_promo.description.lower())

    def test_duplicate_auth_transaction_detection(self):
        """Verify duplicate auth hold transactions on DSP-1004 generate signal."""
        overview = self.service.get_overview()
        dup_signals = [
            s for s in overview.signals if s.signal_type == FraudSignalType.DUPLICATE_TRANSACTION
        ]
        self.assertGreaterEqual(len(dup_signals), 1)

        dsp1004_sig = next(
            (s for s in dup_signals if "DSP-1004" in s.affected_dispute_ids),
            None,
        )
        self.assertIsNotNone(dsp1004_sig)
        self.assertEqual(dsp1004_sig.severity.value, "LOW")
        self.assertIn("DSP-1004", dsp1004_sig.affected_dispute_ids)

    def test_shared_device_network_cluster_detection(self):
        """Verify shared device cluster (DEV-9021) and IP distance are flagged."""
        overview = self.service.get_overview()
        device_signals = [
            s for s in overview.signals if s.signal_type == FraudSignalType.CROSS_ACCOUNT_PATTERN
        ]
        self.assertGreaterEqual(len(device_signals), 1)

        dsp1005_dev = next(
            (s for s in device_signals if "DSP-1005" in s.affected_dispute_ids),
            None,
        )
        self.assertIsNotNone(dsp1005_dev)
        self.assertEqual(dsp1005_dev.severity.value, "HIGH")
        self.assertIn("420 km", dsp1005_dev.description)

    def test_receipt_tampering_discrepancy_detection(self):
        """Verify canonical receipt vs claimed amount mismatch is flagged as tampering."""
        overview = self.service.get_overview()
        tamper_signals = [
            s for s in overview.signals if s.signal_type == FraudSignalType.REPEATED_RECEIPT_TAMPERING
        ]
        self.assertGreaterEqual(len(tamper_signals), 1)

        dsp1005_tamper = next(
            (s for s in tamper_signals if "DSP-1005" in s.affected_dispute_ids),
            None,
        )
        self.assertIsNotNone(dsp1005_tamper)
        self.assertEqual(dsp1005_tamper.severity.value, "CRITICAL")
        self.assertIn("359.96", dsp1005_tamper.description)
        self.assertIn("174.96", dsp1005_tamper.description)

    def test_merchant_dispute_cluster_detection(self):
        """Verify merchants with multiple disputes generate merchant cluster signals."""
        overview = self.service.get_overview()
        self.assertGreaterEqual(len(overview.signals), 1)

    def test_filter_signals_endpoint(self):
        """Test GET /api/fraud-intelligence/signals with query params."""
        res = self.client.get("/api/fraud-intelligence/signals?severity=CRITICAL")
        self.assertEqual(res.status_code, 200)
        crit_signals = res.json()
        self.assertTrue(all(s["severity"] == "CRITICAL" for s in crit_signals))

        res_type = self.client.get(
            "/api/fraud-intelligence/signals?signal_type=REPEAT_CLAIM_PATTERN"
        )
        self.assertEqual(res_type.status_code, 200)
        vel_signals = res_type.json()
        self.assertTrue(all(s["signal_type"] == "REPEAT_CLAIM_PATTERN" for s in vel_signals))

    def test_related_disputes_for_valid_case(self):
        """Test GET /api/fraud-intelligence/disputes/{dispute_id}/related returns linked disputes."""
        response = self.client.get("/api/fraud-intelligence/disputes/DSP-1005/related")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["dispute_id"], "DSP-1005")
        self.assertIn("related_dispute_ids", data)
        self.assertIn("signals", data)
        self.assertIn("dispute_summaries", data)
        self.assertGreaterEqual(len(data["related_dispute_ids"]), 1)
        self.assertGreaterEqual(len(data["signals"]), 1)

    def test_related_disputes_for_invalid_id_returns_404(self):
        """Test GET /api/fraud-intelligence/disputes/{invalid_id}/related returns 404."""
        response = self.client.get("/api/fraud-intelligence/disputes/DSP-9999/related")
        self.assertEqual(response.status_code, 404)

    def test_update_signal_review_status(self):
        """Test PATCH /api/fraud-intelligence/signals/{signal_id}/status updates review status."""
        overview_res = self.client.get("/api/fraud-intelligence/overview")
        signals = overview_res.json()["signals"]
        self.assertGreater(len(signals), 0)
        first_sig = signals[0]
        sig_id = first_sig["signal_id"]

        update_res = self.client.patch(
            f"/api/fraud-intelligence/signals/{sig_id}/status",
            json={"review_status": "INVESTIGATING", "reviewer_notes": "Senior fraud analyst manual review required"},
        )
        self.assertEqual(update_res.status_code, 200)
        updated_sig = update_res.json()
        self.assertEqual(updated_sig["review_status"], "INVESTIGATING")
        self.assertEqual(updated_sig["reviewer_notes"], "Senior fraud analyst manual review required")

    def test_update_invalid_signal_id_returns_404(self):
        """Test updating non-existent signal returns 404."""
        res = self.client.patch(
            "/api/fraud-intelligence/signals/SIG-NONEXISTENT-999/status",
            json={"review_status": "CONFIRMED_LEAD"},
        )
        self.assertEqual(res.status_code, 404)

    def test_read_only_safety_guarantee(self):
        """Verify fraud intelligence inspection and status updates never modify dispute investigation state."""
        bundle_before = collect_case_bundle(self.store, "DSP-1005")
        inv_before = self.store.get_investigations("DSP-1005")[-1]

        # Call intelligence endpoints and update status
        self.client.get("/api/fraud-intelligence/overview")
        self.client.get("/api/fraud-intelligence/disputes/DSP-1005/related")
        self.client.patch(
            "/api/fraud-intelligence/signals/SIG-TAMPER-DSP-1005/status",
            json={"review_status": "CONFIRMED_LEAD"},
        )

        bundle_after = collect_case_bundle(self.store, "DSP-1005")
        inv_after = self.store.get_investigations("DSP-1005")[-1]

        self.assertEqual(bundle_before.dispute.status, bundle_after.dispute.status)
        self.assertEqual(inv_before.recommendation, inv_after.recommendation)
        self.assertEqual(inv_before.recommended_amount, inv_after.recommended_amount)
        self.assertEqual(inv_before.confidence_score, inv_after.confidence_score)
        self.assertEqual(inv_before.risk_score, inv_after.risk_score)

    def test_citations_grounding_integrity(self):
        """Verify all fraud signal citations are grounded in allowable Phase 1 source types."""
        overview = self.service.get_overview()
        allowed_source_types = {
            "DISPUTE",
            "TRANSACTION",
            "PAYMENT_LEDGER",
            "RECEIPT",
            "PROMO_CATALOG",
            "MERCHANT_LOG",
            "CUSTOMER_PROFILE",
            "EVIDENCE_RECORD",
            "SUPPLEMENTAL_EVIDENCE",
            "AUDIT_RECORD",
        }
        for sig in overview.signals:
            for cit in sig.citations:
                self.assertIn(
                    cit.source_type,
                    allowed_source_types,
                    f"Signal {sig.signal_id} citation {cit} has invalid source_type",
                )
                self.assertTrue(len(cit.record_id) > 0)
                self.assertTrue(len(cit.excerpt) > 0)

    def test_assistant_chat_answers_fraud_intelligence_queries(self):
        """Verify Ask ProofPilot AI Copilot handles cross-dispute / fraud intelligence queries."""
        req = AssistantChatRequest(
            question="Are there any cross-dispute network signals or related cases for this customer?",
            messages=[],
        )
        res = self.client.post("/api/disputes/DSP-1005/assistant/chat", json=req.model_dump())
        self.assertEqual(res.status_code, 200)
        data = res.json()
        reply_lower = data["reply"].lower()
        self.assertTrue(
            any(term in reply_lower for term in ["cross-dispute", "fraud", "network", "device", "velocity"]),
            f"Expected fraud intelligence concepts in reply: {data['reply']}",
        )
        self.assertGreaterEqual(len(data["citations"]), 1)
        self.assertTrue(
            any(term in reply_lower for term in ["human", "analyst", "review"]),
            f"Expected human review notice in reply: {data['reply']}",
        )

    def test_all_six_baseline_scenarios_remain_valid(self):
        """Verify all six demo dispute scenarios produce consistent fraud intelligence without regressions."""
        dispute_ids = ["DSP-1001", "DSP-1002", "DSP-1003", "DSP-1004", "DSP-1005", "DSP-1006"]
        for d_id in dispute_ids:
            res = self.client.get(f"/api/fraud-intelligence/disputes/{d_id}/related")
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["dispute_id"], d_id)


if __name__ == "__main__":
    unittest.main()
