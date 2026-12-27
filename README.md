# ProofPilot AI

> **"Every Claim Deserves Proof."**

An AI-powered dispute investigation and fraud detection platform built for the **Trust and Support** category.

ProofPilot AI cross-references multiple independent data sources to investigate customer-merchant disputes, verify itemized bills against promotional offer terms, surface conflicts and suspicious patterns, produce explainable confidence-scored recommendations, **reconsider decisions when new evidence arrives**, and **enforce human-in-the-loop approval** before any outcome is finalized.

---

## Live Application

- **Live Frontend:** https://proofpilot-ai.uzairkh4556.workers.dev
- **Backend API:** https://proofpilot-backend-wkdaj734oa-uc.a.run.app
- **GitHub Repository:** https://github.com/Pigeon4556/ProofPilot-AI

---

## Key Capabilities

1. **Multi-Source Dispute Investigation** — Queries separate mock JSON source stores (`transactions`, `receipts`, `promo_offers`, `merchant_logs`, `customer_profiles`) rather than a single flattened object.

2. **Bill vs. Promotional Offer Verification** — Rule-by-rule checks for validity dates, active status, participating merchant, eligible categories, minimum spend, discount caps, non-stacking rules, and partial-return clawback math.

3. **Conflict & Fraud Pattern Detection** — Flags bill-vs-charge mismatches, tampered invoice PDF metadata, duplicate pending auth holds, dispute velocity, shared device clusters, IP distance anomalies, and delivery contradictions.

4. **Explainable Recommendations & Confidence Scoring** — Every recommendation shows its exact weighted confidence factor breakdown and source citations.

5. **Dynamic Reassessment (`v1 → v2 → v3`)** — Attach new evidence, including one-click demo presets, to re-run the investigation and inspect a live **Before vs. After Diff** showing recommendation shifts, confidence changes, payout changes, and resolved or new conflicts.

6. **Human-in-the-Loop Approval Gate** — No decision is auto-finalized. Analysts explicitly approve, override, request information, or escalate with mandatory rationale logged to an audit trail.

---

## Architecture

### Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| Styling | Tailwind CSS |
| Charts | Recharts |
| Icons | Lucide Icons |
| Backend | Python 3.12, FastAPI |
| Data Validation | Pydantic v2 |
| AI Architecture | Pluggable AI Provider |
| Frontend Hosting | Cloudflare Workers |
| Backend Hosting | Google Cloud Run |
| AI Platform Configuration | Google Vertex AI |

### Project Structure

```text
ProofPilot-AI/
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   ├── components/
│   │   ├── pages/
│   │   └── ...
│   ├── public/
│   └── ...
│
├── backend/
│   ├── app/
│   │   ├── ai/
│   │   ├── services/
│   │   └── main.py
│   │
│   ├── data/
│   │   ├── seed/
│   │   └── state/
│   │
│   ├── Dockerfile
│   ├── .dockerignore
│   └── requirements.txt
│
└── README.mdfor durable, multi-region evidence document retention.

Backend Components
- data/seed/ — Independent read-only JSON datasets used for investigation scenarios.
- data/state/ — Local runtime persistence and demo reset functionality.
- app/ai/ — Pluggable AI provider architecture.
- app/services/ — Promotional offer verifier, conflict detector, pattern detector, recommendation scorer, reassessment diff engine, and approval workflows.
Deployment Architecture
                  USER
                    |
                    v
          CLOUDFLARE WORKERS
             React Frontend
                    |
               HTTPS API
                    |
                    v
           GOOGLE CLOUD RUN
              FastAPI API
                    |
                    v
          INVESTIGATION SERVICES
                    |
          +---------+---------+
          |                   |
          v                   v
     JSON DATA STORES    AI PROVIDER LAYER
                              |
                              v
                      AI INTEGRATION


The frontend and backend are deployed independently. The frontend communicates with the FastAPI backend using the configured API base URL.
AI Provider Architecture
ProofPilot AI uses a pluggable AI provider architecture to separate investigation logic from AI service integration.

The deterministic reasoning provider supports predictable investigation outcomes and repeatable demonstration scenarios.

The backend also contains a Gemini provider integration point for Google Vertex AI.
Vertex AI Configuration
The Google Cloud configuration used for the project includes:
- Google Cloud Project: proofpilot-ai-518910
- Model configured: gemini-3.8-flash
- Location: global
- Platform: Google Vertex AI
The configured provider and the provider actually active in the deployed application should be distinguished. AI provider selection depends on the backend runtime configuration.
Reliability and Fallback
A deterministic local reasoning provider can support repeatable investigation workflows when external AI services are unavailable, subject to the configured provider and fallback behavior.
Quick Start (Windows PowerShell)
Prerequisites
- Python 3.12
- Node.js and npm
- Git
- Google Cloud credentials and Vertex AI access if using the Vertex AI integration
1. Clone the Repository
git clone https://github.com/Pigeon4556/ProofPilot-AI.git
cd ProofPilot-AI


2. Start the Backend API
The backend runs at http://127.0.0.1:8000.
cd backend

python -m venv .venv

.\.venv\Scripts\python.exe -m pip install -r requirements.txt

.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000


Interactive API documentation:

http://127.0.0.1:8000/docs

Health endpoint:

http://127.0.0.1:8000/health
3. Start the Frontend Dashboard
Open another PowerShell terminal:
cd frontend

npm.cmd install

npm.cmd run dev


Open the application:

http://localhost:5173
Frontend API Configuration
The frontend uses the VITE_API_BASE_URL environment variable to configure the backend API base URL.

For local development:
VITE_API_BASE_URL=http://localhost:8000


For production, configure it to use the deployed Cloud Run backend URL.
Windows Troubleshooting
If PowerShell blocks npm.ps1, use npm.cmd instead.

If Node.js reports a TLS certificate error (UNABLE_TO_VERIFY_LEAF_SIGNATURE), try:
$env:NODE_OPTIONS='--use-system-ca'


Then run:
npm.cmd install


Curated Hackathon Demo Scenarios
ProofPilot AI includes curated demonstration cases designed to show different dispute investigation and fraud detection workflows.
Case	Scenario	Initial Outcome
DSP-1001	Missed WELCOME20 promo discount on gateway capture	APPROVE_REFUND ($24.00)
DSP-1002	Expired HOLIDAY35 + non-stackable FLASH10 claim	REJECT_CLAIM ($0.00)
DSP-1003	"Star Live Demo: ""Item Not Received"" with stalled tracking"	REQUEST_MORE_EVIDENCE
DSP-1004	Duplicate charge view (1 settled + 1 pending 3DS auth hold)	REQUEST_MORE_EVIDENCE
DSP-1005	Altered PDF invoice exceeds ledger & POS + velocity cluster	ESCALATE_FRAUD_REVIEW
DSP-1006	Partial bundle return breaks SAVE30 minimum spend threshold	PARTIAL_REFUND ($65.00 after $30.00 clawback)
Recommended Live Demo: DSP-1003
DSP-1003 demonstrates the dynamic evidence reassessment workflow.
1. Open dispute DSP-1003.
2. Review the initial REQUEST_MORE_EVIDENCE recommendation.
3. Click Add Evidence & Reassess.
4. Select one of the available evidence presets.
5. Re-run the investigation.
6. Review the Before vs. After Diff.
Example reassessment outcomes:
- Signed Delivery Proof: Can change the recommendation to REJECT_CLAIM.
- Carrier Loss Notice: Can change the recommendation to APPROVE_REFUND ($215.00).
This demonstrates how additional evidence can change an investigation outcome rather than leaving the original recommendation unchanged.

Use the Reset Demo Data button in the sidebar to restore the clean seed state between demonstrations.
Production Deployment & Storage Architecture Notes
ProofPilot AI separates its frontend, backend, investigation services, AI provider layer, and storage responsibilities.
1. Cloud Deployment
Frontend
- Hosting: Cloudflare Workers
- Application: React + TypeScript + Vite
- URL: https://proofpilot-ai.uzairkh4556.workers.dev
Backend
- Hosting: Google Cloud Run
- Framework: FastAPI
- URL: https://proofpilot-backend-wkdaj734oa-uc.a.run.app
2. State & Database Storage Limitations
Current implementation:
- Uses JsonStore with file-backed JSON in backend/data/state/.
- Seed datasets are maintained separately in backend/data/seed/.
- Supports runtime state persistence and demo resets.
Production recommendation:

For reliable horizontal scaling and durable state management, migrate the JSON repository layer to a managed database such as:
- Google Cloud SQL for PostgreSQL
- Google Cloud Firestore
This would support distributed access, stronger transaction guarantees, and durable storage beyond individual container instances.
3. Uploaded Evidence File Storage Limitations
Current implementation:

Uploaded evidence files are stored in the local filesystem under:
backend/data/state/evidence_uploads/{dispute_id}/


Production recommendation:

Integrate Google Cloud Storage for durable evidence file storage.

A production implementation could use:
- Private storage buckets
- Signed URLs for controlled file access
- Server-side encryption
- Appropriate retention and access policies
For example:
gs://proofpilot-evidence-vault/{dispute_id}/


The storage bucket shown above is an architectural example, not a claim that the bucket is already deployed.
Testing & Validation
The project has previously passed:
- Backend automated tests: 69 passed.
- Frontend production build: successful.
- Live frontend and backend deployment: deployed.
- Main dashboard functionality: confirmed working.
The curated demo scenarios provide repeatable workflows for evaluating promotional offer verification, conflict detection, recommendation scoring, evidence reassessment, and human approval.

Test results should be rerun against the final submitted commit if the code changes before submission.
Security & Responsible Use
ProofPilot AI is designed to support investigation and decision-making, not replace human accountability.

Important principles include:
- Human approval before finalizing investigation outcomes.
- Explainable recommendations with confidence factors and source references.
- Audit visibility for analyst actions.
- Controlled handling of uploaded evidence.
- No committing credentials, API keys, or service account files to source control.
- Use of synthetic demonstration data rather than real customer information.
AI-assisted recommendations should be reviewed by an authorized human analyst before a final outcome is approved.
Future Improvements
Potential production improvements include:
- Managed database integration for durable distributed state.
- Cloud object storage for uploaded evidence.
- Expanded AI provider integration and evaluation.
- More advanced fraud pattern analysis.
- Stronger authentication and role-based access controls.
- Enhanced audit retention and monitoring.
- Automated deployment and testing pipelines.
Project Information
Project: ProofPilot AI
Tagline: Every Claim Deserves Proof.
Category: Trust and Support
- Live Application: https://proofpilot-ai.uzairkh4556.workers.dev
- Backend API: https://proofpilot-backend-wkdaj734oa-uc.a.run.app
- GitHub Repository: https://github.com/Pigeon4556/ProofPilot-AI
ProofPilot AI — Every Claim Deserves Proof.
