# ProofPilot AI

### GDG Peshawar BuildSprint 2026

**AI-Powered Dispute Investigation and Resolution Platform**

ProofPilot AI is an intelligent dispute investigation platform that helps businesses analyze payment disputes, evaluate evidence, detect suspicious activity, and recommend appropriate resolutions. It combines transaction data, refund policies, promotional rules, and supporting evidence to produce explainable dispute decisions.

## Live Application

- **Live App:** https://proofpilot-ai.uzairkh4556.workers.dev
- **Backend API:** https://proofpilot-backend-wkdaj734oa-uc.a.run.app
- **GitHub Repository:** https://github.com/Pigeon4556/ProofPilot-AI

## Key Features

- **AI-Assisted Investigation:** Analyzes dispute information and supporting evidence.
- **Evidence Evaluation:** Reviews uploaded evidence and identifies inconsistencies.
- **Fraud Detection:** Identifies suspicious transaction patterns and potential fraud indicators.
- **Policy Validation:** Checks refund eligibility and promotional discount rules.
- **Explainable Decisions:** Provides reasons supporting recommended dispute outcomes.
- **Evidence Management:** Allows additional evidence to be submitted and reassessed.
- **Audit Trail:** Maintains investigation and decision information.
- **Demo Data Reset:** Allows users to reset demonstration scenarios.

## Technology Stack

### Frontend
- React
- TypeScript
- Vite
- Cloudflare Workers

### Backend
- Python
- FastAPI
- Uvicorn
- Google Cloud Run

### AI and Cloud
- Google Cloud Platform
- Vertex AI configuration for Gemini
- Google Cloud Run
- Cloudflare Workers

## Architecture

ProofPilot AI uses a frontend-backend architecture.

1. The React frontend provides the dispute investigation dashboard and user interface.
2. The frontend communicates with the FastAPI backend through API requests.
3. The backend processes dispute records, transaction information, policies, and uploaded evidence.
4. The investigation logic evaluates the available information and produces recommended outcomes.
5. Results are returned to the frontend for review.

### Deployment

- Frontend: Cloudflare Workers
- Backend: Google Cloud Run
- AI configuration: Google Vertex AI Gemini

## Dispute Resolution Outcomes

The platform supports the following outcomes:

| Outcome | Description |
|---|---|
| APPROVE_REFUND | Approves an eligible refund |
| REJECT_CLAIM | Rejects an unsupported or invalid claim |
| REQUEST_MORE_EVIDENCE | Requests additional supporting information |
| PARTIAL_REFUND | Approves a partial refund |
| ESCALATE_FRAUD_REVIEW | Escalates suspicious cases for further investigation |

## Test Scenario Results

The following scenarios demonstrate the application's dispute investigation capabilities.

### DSP-1002: Invalid Promotional Discount

**Scenario:** An expired `HOLIDAY35` coupon was combined with a non-stackable `FLASH10` discount.

**Expected Result:** `REJECT_CLAIM`

**Actual Result:** Claim rejected. The promotional discount conditions were invalid.

### DSP-1003: Item Not Received

**Scenario:** A customer reported that an item was not received, while shipment tracking had stalled.

**Investigation Results:**
1. Initially requested additional evidence.
2. Signed Delivery Proof was submitted, resulting in rejection of the claim.
3. Carrier Loss Notice was subsequently submitted.
4. The system approved a refund of **$215**.

**Outcome:** `APPROVE_REFUND`

### DSP-1004: Duplicate Charge

**Scenario:** The transaction records showed one settled payment and one pending 3DS authorization hold.

**Expected Result:** `REQUEST_MORE_EVIDENCE`

**Actual Result:** Additional evidence was requested rather than immediately treating the pending authorization as a completed duplicate charge.

### DSP-1005: Suspicious Invoice

**Scenario:** An altered PDF invoice exceeded the transaction ledger and POS records. Additional transaction velocity indicators were also present.

**Expected Result:** `ESCALATE_FRAUD_REVIEW`

**Actual Result:** The case was escalated for further fraud investigation.

### DSP-1006: Partial Bundle Return

**Scenario:** A partial bundle return caused the order to fall below the minimum spending requirement for the `SAVE30` promotion.

**Expected Result:** `PARTIAL_REFUND`

**Actual Result:** The promotional discount adjustment was applied, resulting in a partial refund of **$65**.

## Running Locally

### Prerequisites

- Python 3.11+
- Node.js and npm
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/Pigeon4556/ProofPilot-AI.git
cd ProofPilot-AI
```

### 2. Start the Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The backend will be available at:

```text
http://localhost:8000
```

Health check:

```text
http://localhost:8000/health
```

### 3. Start the Frontend

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

The frontend will be available at the local URL displayed by Vite.

## Cloud Deployment

### Backend

The FastAPI backend is deployed using Google Cloud Run.

### Frontend

The React frontend is deployed using Cloudflare Workers.

### Environment Configuration

The backend supports Google Cloud and Vertex AI configuration through environment variables.

Example:

```env
GOOGLE_CLOUD_PROJECT=proofpilot-ai-518910
GOOGLE_CLOUD_LOCATION=global
AI_PROVIDER=vertex
GEMINI_MODEL=gemini-3.8-flash
AI_FALLBACK_TO_LOCAL=true
```

Do not commit API keys, credentials, passwords, or service account files to the repository.

## Testing

The project has previously passed:

- **Backend:** 69 tests passed.
- **Frontend:** Production build completed successfully.

The test scenarios documented above demonstrate the application's dispute investigation and resolution workflows.

## Security Considerations

- Sensitive credentials should be stored in environment variables or secure cloud configuration.
- CORS is configured for the deployed frontend.
- Evidence and transaction information should be handled securely.
- Human review is recommended for important financial and fraud-related decisions.

## Future Improvements

- Persistent cloud database integration.
- Google Cloud Storage for uploaded evidence.
- More advanced AI-assisted evidence analysis.
- Improved fraud detection and risk scoring.
- Expanded reporting and analytics.
- Stronger audit and compliance capabilities.

## Project Information

**Project:** ProofPilot AI  
**Event:** GDG Peshawar BuildSprint 2026  
**Developer:** Uzair  
**Frontend:** Cloudflare Workers  
**Backend:** Google Cloud Run  
**Repository:** [https://github.com/Pigeon4556/ProofPilot-AI](https://github.com/Pigeon4556/ProofPilot-AI)

---

**ProofPilot AI — Making payment dispute resolution smarter, faster, and more transparent.**
