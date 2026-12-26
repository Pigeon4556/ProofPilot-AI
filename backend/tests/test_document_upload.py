import io
import os
import shutil
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import AddEvidenceRequest, EvidenceType
from app.repositories.json_store import JsonStore
from app.services.investigator import ensure_initial_investigations
from app.services.document_parser import (
    MAGIC_BYTES,
    MAX_FILE_SIZE_BYTES,
    detect_and_validate_file,
    sanitize_filename,
    save_and_analyze_upload,
)


class TestDocumentUploadAndAnalysis(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.store = JsonStore()
        self.store.reset_state()
        ensure_initial_investigations(self.store)

        # Target test upload directory
        self.test_upload_dir = Path(__file__).resolve().parent.parent / "data" / "uploads"
        if self.test_upload_dir.exists():
            shutil.rmtree(self.test_upload_dir, ignore_errors=True)

    def tearDown(self):
        self.store.reset_state()
        if self.test_upload_dir.exists():
            shutil.rmtree(self.test_upload_dir, ignore_errors=True)

    def test_sanitize_filename(self):
        self.assertEqual(sanitize_filename("valid_receipt.pdf"), "valid_receipt.pdf")
        self.assertEqual(
            sanitize_filename("../../../etc/passwd.pdf"), "passwd.pdf"
        )
        self.assertEqual(
            sanitize_filename("..\\..\\windows\\system32.dll.pdf"),
            "system32.dll.pdf",
        )
        self.assertEqual(sanitize_filename(""), "document")
        self.assertTrue(sanitize_filename("...").endswith(".pdf"))

    def test_detect_and_validate_magic_bytes(self):
        # Valid PDF
        pdf_bytes = b"%PDF-1.5 test document stream"
        name, ctype = detect_and_validate_file(pdf_bytes, "doc.pdf")
        self.assertEqual(ctype, "application/pdf")
        self.assertTrue(name.endswith(".pdf"))

        # Valid PNG
        png_bytes = MAGIC_BYTES["image/png"] + b"dummy raw image data"
        name, ctype = detect_and_validate_file(png_bytes, "screenshot.png")
        self.assertEqual(ctype, "image/png")
        self.assertTrue(name.endswith(".png"))

        # Valid JPEG
        jpeg_bytes = MAGIC_BYTES["image/jpeg"] + b"dummy raw jpeg stream"
        name, ctype = detect_and_validate_file(jpeg_bytes, "photo.jpeg")
        self.assertEqual(ctype, "image/jpeg")
        self.assertTrue(name.endswith(".jpg") or name.endswith(".jpeg"))

        # Unsupported format (e.g. text/plain or executable)
        with self.assertRaises(ValueError):
            detect_and_validate_file(b"This is just plain text", "test.txt")

        # Empty file
        with self.assertRaises(ValueError):
            detect_and_validate_file(b"", "empty.pdf")

        # Oversized file
        oversized = b"%PDF-1.5" + b"X" * (MAX_FILE_SIZE_BYTES + 1024)
        with self.assertRaises(ValueError):
            detect_and_validate_file(oversized, "big.pdf")

    def test_valid_pdf_upload_and_extraction(self):
        # Construct synthetic PDF byte stream with tracking, txn ID, delivery signal, and amount
        pdf_content = (
            b"%PDF-1.4\n"
            b"1 0 obj << /Length 200 >>\n"
            b"stream\n"
            b"Official Delivery Receipt - Courier Express\n"
            b"Transaction: TXN-998822\n"
            b"Tracking Number: TRK-FEDEX-987654321\n"
            b"Invoice Number: RCP-2026-4410\n"
            b"Total Paid: $249.50\n"
            b"Date: 2026-03-20\n"
            b"Status: Delivered. Signature captured at front door.\n"
            b"endstream\n"
            b"endobj\n"
        )

        initial_evidence_count = len(self.store.get_evidence("DSP-1001"))
        initial_dispute = self.store.get_dispute("DSP-1001")

        response = self.client.post(
            "/api/disputes/DSP-1001/upload-evidence",
            files={"file": ("delivery_proof.pdf", pdf_content, "application/pdf")},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertTrue(data["upload_id"].startswith("UPL-"))
        self.assertEqual(data["dispute_id"], "DSP-1001")
        self.assertEqual(data["content_type"], "application/pdf")
        self.assertEqual(data["file_size_bytes"], len(pdf_content))
        self.assertTrue(len(data["sha256_checksum"]) == 64)
        self.assertTrue(data["analyst_review_required"])

        extracted = data["extracted_data"]
        self.assertEqual(extracted["suggested_evidence_type"], "DELIVERY_PROOF")
        self.assertEqual(extracted["transaction_id"], "TXN-998822")
        self.assertEqual(extracted["tracking_number"], "TRK-FEDEX-987654321")
        self.assertEqual(extracted["invoice_number"], "RCP-2026-4410")
        self.assertEqual(extracted["total_amount"], 249.50)
        self.assertEqual(extracted["date"], "2026-03-20")
        self.assertTrue(extracted["delivery_confirmed"])

        # Critical Safety Assertion: Uploading alone does NOT attach evidence or change dispute state
        self.assertEqual(len(self.store.get_evidence("DSP-1001")), initial_evidence_count)
        after_upload_dispute = self.store.get_dispute("DSP-1001")
        self.assertEqual(after_upload_dispute.status, initial_dispute.status)

        # Verify audit log was emitted for upload
        logs = self.store.get_audit_logs("DSP-1001")
        upload_logs = [log for log in logs if log.event_type == "EVIDENCE_UPLOADED"]
        self.assertTrue(len(upload_logs) > 0)
        self.assertEqual(upload_logs[0].metadata.get("upload_id"), data["upload_id"])

    def test_valid_image_upload(self):
        png_content = MAGIC_BYTES["image/png"] + b"\x00\x00\x00\rIHDR" + b"dummy png content"
        response = self.client.post(
            "/api/disputes/DSP-1001/upload-evidence",
            files={"file": ("screenshot.png", png_content, "image/png")},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["content_type"], "image/png")
        self.assertTrue(data["analyst_review_required"])
        self.assertEqual(data["extracted_data"]["verification_status"], "NEEDS_REVIEW")

    def test_unsupported_file_format_rejection(self):
        bad_content = b"echo 'malicious script' && rm -rf /"
        response = self.client.post(
            "/api/disputes/DSP-1001/upload-evidence",
            files={"file": ("exploit.sh", bad_content, "application/x-sh")},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Unsupported file format", response.json()["detail"])

    def test_oversized_file_rejection(self):
        large_bytes = MAGIC_BYTES["application/pdf"] + b"0" * (MAX_FILE_SIZE_BYTES + 1024)
        response = self.client.post(
            "/api/disputes/DSP-1001/upload-evidence",
            files={"file": ("too_big.pdf", large_bytes, "application/pdf")},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("exceeds maximum allowed limit", response.json()["detail"])

    def test_nonexistent_dispute_rejection(self):
        pdf_content = b"%PDF-1.4 dummy header"
        response = self.client.post(
            "/api/disputes/DSP-9999/upload-evidence",
            files={"file": ("test.pdf", pdf_content, "application/pdf")},
        )
        self.assertEqual(response.status_code, 404)

    def test_path_traversal_in_filename_and_dispute_id(self):
        # 1. Path traversal in uploaded filename
        pdf_content = b"%PDF-1.4 valid pdf content"
        response = self.client.post(
            "/api/disputes/DSP-1001/upload-evidence",
            files={"file": ("../../../../etc/passwd.pdf", pdf_content, "application/pdf")},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertNotIn("..", data["original_filename"])
        self.assertNotIn("/", data["original_filename"])
        self.assertNotIn("\\", data["original_filename"])

        # 2. Path traversal in dispute_id
        with self.assertRaises(ValueError):
            save_and_analyze_upload(
                dispute_id="DSP-1001/../../malicious",
                raw_bytes=pdf_content,
                original_filename="doc.pdf",
            )

    def test_analyst_confirmation_attaches_evidence_and_reassesses(self):
        pdf_content = (
            b"%PDF-1.4\n"
            b"Carrier Official Loss Notice\n"
            b"Tracking: TRK-LOST-887766\n"
            b"Status: Package lost in transit. Shipper claim approved.\n"
        )
        upload_resp = self.client.post(
            "/api/disputes/DSP-1001/upload-evidence",
            files={"file": ("carrier_loss.pdf", pdf_content, "application/pdf")},
        )
        self.assertEqual(upload_resp.status_code, 200)
        upload_data = upload_resp.json()

        # Analyst confirms and submits verified evidence
        payload = AddEvidenceRequest(
            evidence_type=EvidenceType.CARRIER_LOSS_NOTICE,
            title="Carrier Official Loss Notice (Verified)",
            source_name="FedEx Claims Department",
            submitted_by="Lead Analyst Sarah Chen",
            summary="Carrier documentation confirms package was lost in transit and shipper claim approved.",
            structured_data={
                "carrier_loss_confirmed": True,
                "tracking_number": "TRK-LOST-887766",
                "loss_declared_date": "2026-03-21",
            },
            trust_level="HIGH",
            auto_reinvestigate=True,
            upload_id=upload_data["upload_id"],
            original_filename=upload_data["original_filename"],
            sha256_checksum=upload_data["sha256_checksum"],
            analyst_confirmed=True,
        )

        attach_resp = self.client.post(
            "/api/disputes/DSP-1001/evidence",
            json=payload.model_dump(mode="json"),
        )
        self.assertEqual(attach_resp.status_code, 200)
        attach_data = attach_resp.json()

        # Evidence is now attached
        self.assertIsNotNone(attach_data["evidence"])
        self.assertEqual(attach_data["evidence"]["structured_data"]["upload_id"], upload_data["upload_id"])
        self.assertEqual(attach_data["evidence"]["structured_data"]["sha256_checksum"], upload_data["sha256_checksum"])
        self.assertTrue(attach_data["evidence"]["structured_data"]["analyst_confirmed"])

        # Reinvestigation occurred
        self.assertIsNotNone(attach_data["investigation"])
        self.assertEqual(
            attach_data["investigation"]["recommendation"],
            "APPROVE_REFUND",
        )

        # Audit logs verify attachment
        logs = self.store.get_audit_logs("DSP-1001")
        evidence_added_logs = [l for l in logs if l.event_type in ("EVIDENCE_ADDED", "EVIDENCE_CONFIRMED")]
        self.assertTrue(len(evidence_added_logs) > 0)
        self.assertEqual(
            evidence_added_logs[0].metadata.get("upload_id"),
            upload_data["upload_id"],
        )

    def test_duplicate_upload_detection(self):
        pdf_content = b"%PDF-1.4 unique duplicate test content"
        # 1. First upload and attach
        res1 = self.client.post(
            "/api/disputes/DSP-1001/upload-evidence",
            files={"file": ("receipt.pdf", pdf_content, "application/pdf")},
        )
        data1 = res1.json()

        self.client.post(
            "/api/disputes/DSP-1001/evidence",
            json=AddEvidenceRequest(
                evidence_type=EvidenceType.MERCHANT_STATEMENT,
                title="Merchant Statement",
                source_name="Merchant",
                submitted_by="Analyst",
                summary="Initial statement",
                structured_data={"sha256_checksum": data1["sha256_checksum"]},
                trust_level="HIGH",
                sha256_checksum=data1["sha256_checksum"],
                analyst_confirmed=True,
            ).model_dump(mode="json"),
        )

        # 2. Second upload of identical file
        res2 = self.client.post(
            "/api/disputes/DSP-1001/upload-evidence",
            files={"file": ("receipt_copy.pdf", pdf_content, "application/pdf")},
        )
        self.assertEqual(res2.status_code, 200)
        data2 = res2.json()
        self.assertIn("Identical file checksum already attached", data2["extracted_data"]["summary"])

    def test_dispute_folder_isolation(self):
        pdf_content = b"%PDF-1.4 isolation test"
        res1 = self.client.post(
            "/api/disputes/DSP-1001/upload-evidence",
            files={"file": ("file1.pdf", pdf_content, "application/pdf")},
        )
        res2 = self.client.post(
            "/api/disputes/DSP-1002/upload-evidence",
            files={"file": ("file2.pdf", pdf_content, "application/pdf")},
        )
        self.assertEqual(res1.status_code, 200)
        self.assertEqual(res2.status_code, 200)

        # Check directories on disk
        dsp1_dir = self.test_upload_dir / "DSP-1001"
        dsp2_dir = self.test_upload_dir / "DSP-1002"

        self.assertTrue(dsp1_dir.exists())
        self.assertTrue(dsp2_dir.exists())
        self.assertTrue(len(list(dsp1_dir.iterdir())) >= 1)
        self.assertTrue(len(list(dsp2_dir.iterdir())) >= 1)

    def test_synthetic_carrier_document_extraction_and_missing_fields(self):
        sample_pdf_text = (
            b"%PDF-1.4\n"
            b"1 0 obj << /Length 500 >>\n"
            b"stream\n"
            b"SAMPLE CARRIER EVIDENCE REPORT\n"
            b"DEMO DATA ONLY - SYNTHETIC DOCUMENT.\n"
            b"This file is created solely to test the ProofPilot AI evidence-upload workflow. It is not issued by a carrier and must not be used as real proof of delivery.\n"
            b"Dispute reference: DSP-1001\n"
            b"Order reference: ORD-9041\n"
            b"Carrier name: Apex Parcel (fictional test carrier)\n"
            b"Tracking number: TEST-APX-0000-9041\n"
            b"Tracking event (synthetic): Marked delivered on 2026-12-26 16:10\n"
            b"Proof-of-delivery fields:\n"
            b"Recipient name / signature: NOT PROVIDED\n"
            b"Delivery photograph: NOT PROVIDED\n"
            b"GPS coordinates: NOT PROVIDED\n"
            b"Carrier-issued verification URL: NOT PROVIDED\n"
            b"Authenticity / issuer verification: NOT VERIFIED - synthetic demo\n"
            b"endstream\n"
            b"endobj\n"
        )
        res = self.client.post(
            "/api/disputes/DSP-1001/upload-evidence",
            files={"file": ("proofpilot_sample_carrier_evidence_demo.pdf", sample_pdf_text, "application/pdf")},
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        extracted = data["extracted_data"]

        # 1. Extracted carrier identity from content
        self.assertIn("Apex Parcel", extracted["suggested_source_name"])
        self.assertNotIn("FedEx", extracted["suggested_source_name"])

        # 2. Labeled as synthetic and unverified
        self.assertEqual(extracted["verification_status"], "UNVERIFIED")
        self.assertLessEqual(extracted["confidence_score"], 40)
        self.assertTrue(extracted["suggested_title"].startswith("[UNVERIFIED SYNTHETIC]"))

        # 3. Missing proof fields identified
        field_names = {f["field_name"]: f["value"] for f in extracted["fields"]}
        self.assertIn("recipient_signature", field_names)
        self.assertEqual(field_names["recipient_signature"], "NOT PROVIDED")
        self.assertIn("delivery_photograph", field_names)
        self.assertEqual(field_names["delivery_photograph"], "NOT PROVIDED")
        self.assertIn("gps_coordinates", field_names)
        self.assertEqual(field_names["gps_coordinates"], "NOT PROVIDED")
        self.assertIn("verification_url", field_names)
        self.assertEqual(field_names["verification_url"], "NOT PROVIDED")

    def test_conflicting_metadata_filename_does_not_override_pdf_contents(self):
        sample_pdf_text = (
            b"%PDF-1.4\n"
            b"1 0 obj << /Length 300 >>\n"
            b"stream\n"
            b"Carrier name: Apex Parcel (fictional test carrier)\n"
            b"Tracking number: TEST-APX-0000-9041\n"
            b"DEMO DATA ONLY - SYNTHETIC DOCUMENT.\n"
            b"Recipient name / signature: NOT PROVIDED\n"
            b"Delivery photograph: NOT PROVIDED\n"
            b"GPS coordinates: NOT PROVIDED\n"
            b"Carrier-issued verification URL: NOT PROVIDED\n"
            b"endstream\n"
            b"endobj\n"
        )
        # Upload with misleading filename attempting to trick parser into FedEx
        res = self.client.post(
            "/api/disputes/DSP-1001/upload-evidence",
            files={"file": ("official_fedex_priority_delivery_portal_verified_pod.pdf", sample_pdf_text, "application/pdf")},
        )
        self.assertEqual(res.status_code, 200)
        extracted = res.json()["extracted_data"]

        # Filename must be ignored in favor of actual document contents
        self.assertIn("Apex Parcel", extracted["suggested_source_name"])
        self.assertNotIn("FedEx", extracted["suggested_source_name"])
        self.assertEqual(extracted["verification_status"], "UNVERIFIED")

    def test_unverified_synthetic_evidence_does_not_change_dispute_recommendation(self):
        # DSP-1001 baseline recommendation
        initial_investigation = self.store.get_investigations("DSP-1001")[-1]
        baseline_rec = initial_investigation.recommendation
        baseline_amount = initial_investigation.recommended_amount

        # Attach synthetic evidence with LOW trust
        payload = AddEvidenceRequest(
            evidence_type=EvidenceType.DELIVERY_PROOF,
            title="[UNVERIFIED SYNTHETIC] Carrier Document - Apex Parcel",
            source_name="Apex Parcel (fictional test carrier)",
            submitted_by="Test Analyst",
            summary="Synthetic carrier demo document with missing signature, photo, GPS, and URL.",
            structured_data={
                "is_synthetic": True,
                "verification_status": "UNVERIFIED",
                "delivery_status": "DELIVERED",
                "carrier": "Apex Parcel (fictional test carrier)",
            },
            trust_level="LOW",
            auto_reinvestigate=True,
            analyst_confirmed=True,
        )
        res = self.client.post(
            "/api/disputes/DSP-1001/evidence",
            json=payload.model_dump(mode="json"),
        )
        self.assertEqual(res.status_code, 200)
        reassessment = res.json()["investigation"]

        # Critical: Recommendation and refund amount remain unchanged from baseline
        self.assertEqual(reassessment["recommendation"], baseline_rec.value)
        self.assertEqual(reassessment["recommended_amount"], baseline_amount)


if __name__ == "__main__":
    unittest.main()
