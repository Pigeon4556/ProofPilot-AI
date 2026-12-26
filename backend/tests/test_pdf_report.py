import io
import unittest
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.main import app
from app.models.schemas import (
    AddEvidenceRequest,
    EvidenceType,
    HumanApprovalRequest,
    HumanDecisionType,
    RecommendationAction,
)
from app.repositories.json_store import JsonStore
from app.services.data_collector import collect_case_bundle
from app.services.investigator import run_investigation
from app.services.pdf_report_service import (
    PdfReportService,
    mask_customer_email,
    mask_customer_name,
)


class TestPdfReportGeneration(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.store = JsonStore()
        self.store.reset_state()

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

    def test_successful_pdf_generation_endpoint(self):
        """Test GET /api/disputes/{dispute_id}/report/pdf returns valid PDF stream."""
        response = self.client.get("/api/disputes/DSP-1001/report/pdf")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertGreater(len(response.content), 1000)

        # Parse with PdfReader to confirm PDF structure integrity
        reader = PdfReader(io.BytesIO(response.content))
        self.assertGreaterEqual(len(reader.pages), 1)

    def test_correct_content_type_and_download_filename(self):
        """Test Content-Type and Content-Disposition filename headers."""
        response = self.client.get("/api/disputes/DSP-1002/report/pdf")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], "application/pdf")
        disp_header = response.headers.get("content-disposition", "")
        self.assertIn("attachment", disp_header)
        self.assertIn("proofpilot_investigation_DSP-1002.pdf", disp_header)

    def test_missing_or_invalid_dispute_id_returns_404(self):
        """Test 404 response for nonexistent dispute IDs."""
        response = self.client.get("/api/disputes/DSP-9999/report/pdf")
        self.assertEqual(response.status_code, 404)
        self.assertIn("not found", response.json()["detail"].lower())

        bad_resp = self.client.get("/api/disputes/INVALID_ID/report/pdf")
        self.assertEqual(bad_resp.status_code, 404)

    def test_dispute_isolation_in_generated_reports(self):
        """Ensure generated PDF contains only the requested dispute's records."""
        resp1 = self.client.get("/api/disputes/DSP-1001/report/pdf")
        resp2 = self.client.get("/api/disputes/DSP-1002/report/pdf")

        reader1 = PdfReader(io.BytesIO(resp1.content))
        text1 = " ".join(page.extract_text() or "" for page in reader1.pages)

        reader2 = PdfReader(io.BytesIO(resp2.content))
        text2 = " ".join(page.extract_text() or "" for page in reader2.pages)

        self.assertIn("DSP-1001", text1)
        self.assertNotIn("DSP-1002", text1)

        self.assertIn("DSP-1002", text2)
        self.assertNotIn("DSP-1001", text2)

    def test_customer_pii_masking_unit_and_report(self):
        """Verify customer name and email masking functions and PDF text."""
        # Unit checks
        self.assertEqual(mask_customer_name("Jane Doe"), "J*** D***")
        self.assertEqual(mask_customer_name("Alice"), "A***")
        self.assertEqual(mask_customer_email("jane.doe@example.com"), "j***e@example.com")
        self.assertEqual(mask_customer_email("me@test.com"), "m***@test.com")

        # In report
        bundle = collect_case_bundle(self.store, "DSP-1001")
        assert bundle is not None
        raw_email = bundle.customer.email
        raw_name = bundle.customer.name

        resp = self.client.get("/api/disputes/DSP-1001/report/pdf")
        reader = PdfReader(io.BytesIO(resp.content))
        full_text = " ".join(page.extract_text() or "" for page in reader.pages)

        # Raw unmasked email and name must NOT appear in plaintext
        self.assertNotIn(raw_email, full_text)
        self.assertNotIn(raw_name, full_text)
        # Masked email & name must be present
        self.assertIn("@", full_text)
        self.assertIn("***", full_text)

    def test_confidentiality_watermark_and_notice(self):
        """Verify confidentiality markers and human-in-the-loop notice."""
        resp = self.client.get("/api/disputes/DSP-1001/report/pdf")
        reader = PdfReader(io.BytesIO(resp.content))
        full_text = " ".join(page.extract_text() or "" for page in reader.pages)

        self.assertIn("CONFIDENTIAL", full_text)
        self.assertIn("HUMAN-IN-THE-LOOP", full_text)
        self.assertIn("PROOFPILOT AI", full_text)

    def test_citation_inclusion_and_traceability(self):
        """Verify all citations in report are grounded in authoritative case records."""
        service = PdfReportService(self.store)
        bundle = collect_case_bundle(self.store, "DSP-1001")
        assert bundle is not None

        investigations = self.store.get_investigations("DSP-1001")
        latest_inv = investigations[-1]

        valid_record_ids = {
            bundle.dispute.dispute_id,
            bundle.transaction.transaction_id,
            bundle.receipt.receipt_id,
            bundle.merchant_log.log_id,
            bundle.customer.customer_id,
        }
        if bundle.promo_offer:
            valid_record_ids.add(bundle.promo_offer.promo_code)
        if bundle.secondary_promo_offer:
            valid_record_ids.add(bundle.secondary_promo_offer.promo_code)
        for e in bundle.evidence:
            valid_record_ids.add(e.evidence_id)

        # All citations from latest investigation must reference valid record IDs
        for cit in latest_inv.recommendation_citations:
            self.assertIn(cit.record_id, valid_record_ids)

        # Generate report and confirm citations section renders
        pdf_bytes = service.generate_report("DSP-1001")
        reader = PdfReader(io.BytesIO(pdf_bytes))
        full_text = " ".join(page.extract_text() or "" for page in reader.pages)

        self.assertIn("Authoritative Source Citation Index", full_text)
        self.assertIn("CIT-01", full_text)

    def test_missing_optional_information_handled_gracefully(self):
        """Dispute with no promo (e.g. DSP-1004) generates clean report without errors."""
        resp = self.client.get("/api/disputes/DSP-1004/report/pdf")
        self.assertEqual(resp.status_code, 200)

        reader = PdfReader(io.BytesIO(resp.content))
        full_text = " ".join(page.extract_text() or "" for page in reader.pages)
        self.assertIn("DSP-1004", full_text)
        self.assertIn("Promotional Offer & Discount Analysis", full_text)

    def test_historical_investigation_version_preservation(self):
        """Adding evidence and creating v2 retains v1 and v2 history in PDF report."""
        # Attach supplemental evidence
        add_ev = AddEvidenceRequest(
            evidence_type=EvidenceType.CARRIER_LOSS_NOTICE,
            title="Carrier Official Loss Certificate",
            source_name="ExpressCourier Claims",
            submitted_by="investigator@proofpilot.ai",
            summary="Carrier acknowledges shipment lost in transit.",
            structured_data={"carrier_status": "LOST_IN_TRANSIT", "claim_settled": True},
            trust_level="HIGH",
        )
        res = self.client.post("/api/disputes/DSP-1003/evidence", json=add_ev.model_dump(mode="json"))
        self.assertEqual(res.status_code, 200)

        # Verify 2 versions exist
        invs = self.store.get_investigations("DSP-1003")
        self.assertEqual(len(invs), 2)

        resp = self.client.get("/api/disputes/DSP-1003/report/pdf")
        self.assertEqual(resp.status_code, 200)
        reader = PdfReader(io.BytesIO(resp.content))
        full_text = " ".join(page.extract_text() or "" for page in reader.pages)

        self.assertIn("v1", full_text)
        self.assertIn("v2", full_text)

    def test_pdf_generation_is_strictly_read_only(self):
        """Calling report endpoint does not mutate dispute, create runs, or add audit entries."""
        inv_before = len(self.store.get_investigations("DSP-1001"))
        audit_before = len(self.store.get_audit_logs("DSP-1001"))
        disp_before = self.store.get_dispute("DSP-1001")
        assert disp_before is not None
        status_before = disp_before.status

        # Call report multiple times
        self.client.get("/api/disputes/DSP-1001/report/pdf")
        self.client.get("/api/disputes/DSP-1001/report/pdf")

        inv_after = len(self.store.get_investigations("DSP-1001"))
        audit_after = len(self.store.get_audit_logs("DSP-1001"))
        disp_after = self.store.get_dispute("DSP-1001")
        assert disp_after is not None

        self.assertEqual(inv_before, inv_after)
        self.assertEqual(audit_before, audit_after)
        self.assertEqual(status_before, disp_after.status)

    def test_human_approval_status_representation(self):
        """Report distinguishes pending approval from authorized approval."""
        # 1. Before approval -> Pending notice
        resp_pending = self.client.get("/api/disputes/DSP-1001/report/pdf")
        reader_pending = PdfReader(io.BytesIO(resp_pending.content))
        text_pending = " ".join(page.extract_text() or "" for page in reader_pending.pages)
        self.assertIn("PENDING HUMAN", text_pending)

        # 2. Submit approval
        approval_req = HumanApprovalRequest(
            decision=HumanDecisionType.APPROVE_RECOMMENDATION,
            final_action=RecommendationAction.APPROVE_REFUND,
            final_amount=32.00,
            reviewer_name="Sarah Connor",
            reviewer_role="Senior Dispute Lead",
            note="Verified promo math and carrier log discrepancy.",
        )
        app_resp = self.client.post("/api/disputes/DSP-1001/approve", json=approval_req.model_dump(mode="json"))
        self.assertEqual(app_resp.status_code, 200)

        # 3. After approval -> Reviewer information in report
        resp_approved = self.client.get("/api/disputes/DSP-1001/report/pdf")
        reader_approved = PdfReader(io.BytesIO(resp_approved.content))
        text_approved = " ".join(page.extract_text() or "" for page in reader_approved.pages)

        self.assertIn("Sarah Connor", text_approved)
        self.assertIn("Senior Dispute Lead", text_approved)
        self.assertIn("APPROVE_RECOMMENDATION", text_approved)


if __name__ == "__main__":
    unittest.main()
