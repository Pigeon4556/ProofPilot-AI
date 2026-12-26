import unittest
from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import AddEvidenceRequest, EvidenceType, HumanApprovalRequest
from app.repositories.json_store import JsonStore
from app.services.investigator import run_investigation
from app.services.timeline_service import build_dispute_timeline, compare_investigation_versions


class TestInvestigationTimelineAndVersionComparison(unittest.TestCase):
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

    def test_timeline_chronological_ordering(self):
        response = self.client.get("/api/disputes/DSP-1001/timeline")
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertEqual(data["dispute_id"], "DSP-1001")
        events = data["events"]
        self.assertGreaterEqual(len(events), 2)  # Intake + Investigation run

        # Assert strictly non-decreasing timestamps
        for i in range(len(events) - 1):
            t1 = events[i]["timestamp"]
            t2 = events[i + 1]["timestamp"]
            self.assertLessEqual(
                t1,
                t2,
                f"Event {events[i]['event_id']} ({t1}) is after {events[i+1]['event_id']} ({t2})",
            )

    def test_timeline_dispute_isolation(self):
        response1 = self.client.get("/api/disputes/DSP-1001/timeline")
        response2 = self.client.get("/api/disputes/DSP-1002/timeline")
        self.assertEqual(response1.status_code, 200)
        self.assertEqual(response2.status_code, 200)

        events1 = response1.json()["events"]
        events2 = response2.json()["events"]

        self.assertTrue(all(e["dispute_id"] == "DSP-1001" for e in events1))
        self.assertTrue(all(e["dispute_id"] == "DSP-1002" for e in events2))

        # Nonexistent dispute returns 404
        bad_resp = self.client.get("/api/disputes/DSP-9999/timeline")
        self.assertEqual(bad_resp.status_code, 404)

    def test_timeline_event_types_and_metadata(self):
        timeline = build_dispute_timeline(self.store, "DSP-1001")
        event_types = [e.event_type for e in timeline.events]

        self.assertIn("CASE_CREATED", event_types)
        self.assertIn("INVESTIGATION_RUN", event_types)

        intake_event = next(e for e in timeline.events if e.event_type == "CASE_CREATED")
        self.assertEqual(intake_event.actor_type, "CUSTOMER")
        self.assertIn("claimed_amount", intake_event.metadata)

        run_event = next(e for e in timeline.events if e.event_type == "INVESTIGATION_RUN")
        self.assertEqual(run_event.related_version, 1)
        self.assertGreater(len(run_event.citations), 0)

    def test_timeline_with_evidence_reassessment_and_approval(self):
        # 1. Attach verified evidence with analyst confirmation
        ev_payload = AddEvidenceRequest(
            evidence_type=EvidenceType.CARRIER_LOSS_NOTICE,
            title="Carrier Official Loss Confirmation",
            source_name="FedEx Claims Dept",
            submitted_by="Lead Analyst Marcus Vance",
            summary="Carrier documentation confirms package was lost in transit and claim approved.",
            structured_data={
                "carrier_loss_confirmed": True,
                "tracking_number": "TRK-LOST-9988",
            },
            trust_level="HIGH",
            auto_reinvestigate=True,
            analyst_confirmed=True,
        )
        attach_res = self.client.post(
            "/api/disputes/DSP-1001/evidence",
            json=ev_payload.model_dump(mode="json"),
        )
        self.assertEqual(attach_res.status_code, 200)

        # 2. Submit human approval
        app_res = self.client.post(
            "/api/disputes/DSP-1001/approve",
            json={
                "decision": "APPROVE_RECOMMENDATION",
                "final_action": "APPROVE_REFUND",
                "final_amount": 40.0,
                "reviewer_name": "Senior Reviewer Elena Rostova",
                "reviewer_role": "Dispute Supervisor",
                "note": "Authorized based on official carrier loss documentation.",
            },
        )
        self.assertEqual(app_res.status_code, 200)

        # 3. Inspect updated timeline
        response = self.client.get("/api/disputes/DSP-1001/timeline")
        self.assertEqual(response.status_code, 200)
        events = response.json()["events"]
        types = [e["event_type"] for e in events]

        self.assertIn("CASE_CREATED", types)
        self.assertIn("INVESTIGATION_RUN", types)
        self.assertIn("EVIDENCE_CONFIRMED", types)
        self.assertIn("REASSESSMENT_TRIGGERED", types)
        self.assertIn("HUMAN_APPROVAL", types)

        approval_event = next(e for e in events if e["event_type"] == "HUMAN_APPROVAL")
        self.assertEqual(approval_event["actor"], "Senior Reviewer Elena Rostova (Dispute Supervisor)")
        self.assertEqual(approval_event["metadata"]["final_amount"], 24.0)

    def test_version_comparison_identical_versions(self):
        response = self.client.get("/api/disputes/DSP-1001/investigations/compare?v1=1&v2=1")
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertEqual(data["v1_version"], 1)
        self.assertEqual(data["v2_version"], 1)
        self.assertFalse(data["recommendation_changed"])
        self.assertEqual(data["amount_delta"], 0.0)
        self.assertEqual(data["confidence_delta"], 0)
        self.assertEqual(data["risk_score_delta"], 0)
        self.assertIn("identical", data["summary"].lower())

    def test_version_comparison_across_reassessment(self):
        # Trigger reassessment by attaching evidence
        ev_payload = AddEvidenceRequest(
            evidence_type=EvidenceType.CARRIER_LOSS_NOTICE,
            title="Carrier Official Loss Confirmation",
            source_name="FedEx Claims Dept",
            submitted_by="Lead Analyst",
            summary="Carrier documentation confirms package was lost.",
            structured_data={"carrier_loss_confirmed": True},
            trust_level="HIGH",
            auto_reinvestigate=True,
            analyst_confirmed=True,
        )
        self.client.post("/api/disputes/DSP-1001/evidence", json=ev_payload.model_dump(mode="json"))

        response = self.client.get("/api/disputes/DSP-1001/investigations/compare?v1=1&v2=2")
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertEqual(data["v1_version"], 1)
        self.assertEqual(data["v2_version"], 2)
        self.assertIsNotNone(data["reassessment_cause"])

        # Check evidence diff
        self.assertTrue(len(data["evidence_diff"]) >= 1)
        added_items = [e for e in data["evidence_diff"] if e["status"] == "ADDED_IN_V2"]
        self.assertTrue(len(added_items) >= 1)

    def test_version_comparison_invalid_versions(self):
        # Non-existent version v99
        resp = self.client.get("/api/disputes/DSP-1001/investigations/compare?v1=1&v2=99")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("does not exist", resp.json()["detail"])

        # Non-existent dispute
        bad_dispute = self.client.get("/api/disputes/DSP-9999/investigations/compare?v1=1&v2=1")
        self.assertEqual(bad_dispute.status_code, 404)

    def test_timeline_is_read_only(self):
        invs_before = len(self.store.get_investigations("DSP-1001"))
        dispute_before = self.store.get_dispute("DSP-1001")

        self.client.get("/api/disputes/DSP-1001/timeline")
        self.client.get("/api/disputes/DSP-1001/investigations/compare?v1=1&v2=1")

        invs_after = len(self.store.get_investigations("DSP-1001"))
        dispute_after = self.store.get_dispute("DSP-1001")

        self.assertEqual(invs_before, invs_after)
        self.assertEqual(dispute_before.status, dispute_after.status)

    def test_timeline_on_raw_dispute_without_investigations(self):
        # Reset state completely so no investigation runs exist yet
        self.store.reset_state()
        response = self.client.get("/api/disputes/DSP-1001/timeline")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["total_events"], 1)
        self.assertEqual(data["events"][0]["event_type"], "CASE_CREATED")
        self.assertEqual(data["events"][0]["actor_type"], "CUSTOMER")

    def test_citations_valid_and_traceable_in_version_comparison(self):
        # Add evidence to create v2
        ev_payload = AddEvidenceRequest(
            evidence_type=EvidenceType.CARRIER_LOSS_NOTICE,
            title="Carrier Loss Confirmation",
            source_name="FedEx Claims",
            submitted_by="Lead Analyst",
            summary="Carrier confirmed lost.",
            structured_data={"carrier_loss_confirmed": True},
            trust_level="HIGH",
            auto_reinvestigate=True,
            analyst_confirmed=True,
        )
        self.client.post("/api/disputes/DSP-1001/evidence", json=ev_payload.model_dump(mode="json"))

        resp = self.client.get("/api/disputes/DSP-1001/investigations/compare?v1=1&v2=2")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()

        for cit in data["v1_citations"] + data["v2_citations"] + data["new_citations"]:
            self.assertIn("source_type", cit)
            self.assertIn("record_id", cit)
            self.assertIn("field_path", cit)
            self.assertIn("excerpt", cit)
            self.assertTrue(len(cit["record_id"]) > 0)

    def test_historical_evidence_snapshots_unchanged(self):
        v1_run = self.store.get_investigations("DSP-1001")[0]
        v1_ev_used = list(v1_run.evidence_ids_used)
        v1_snapshots = [s.model_dump(mode="json") for s in v1_run.source_snapshots]

        # Trigger v2 reassessment
        ev_payload = AddEvidenceRequest(
            evidence_type=EvidenceType.CARRIER_LOSS_NOTICE,
            title="Carrier Official Loss",
            source_name="FedEx Claims",
            submitted_by="Lead Analyst",
            summary="Carrier confirmed lost package.",
            structured_data={"carrier_loss_confirmed": True},
            trust_level="HIGH",
            auto_reinvestigate=True,
            analyst_confirmed=True,
        )
        self.client.post("/api/disputes/DSP-1001/evidence", json=ev_payload.model_dump(mode="json"))

        # Re-fetch v1 run to verify immutability
        v1_run_after = self.store.get_investigations("DSP-1001")[0]
        self.assertEqual(v1_run_after.evidence_ids_used, v1_ev_used)
        v1_snapshots_after = [s.model_dump(mode="json") for s in v1_run_after.source_snapshots]
        self.assertEqual(v1_snapshots_after, v1_snapshots)



if __name__ == "__main__":
    unittest.main()
