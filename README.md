# ProofPilot AI

> **"Every Claim Deserves Proof."**

An AI-powered dispute investigation and fraud detection platform built for the **Trust and Support** category.

ProofPilot AI cross-references multiple independent data sources to investigate customer-merchant disputes, verify itemized bills against promotional offer terms, surface conflicts and suspicious patterns, produce explainable confidence-scored recommendations, **reconsider decisions when new evidence arrives**, and **enforce human-in-the-loop approval** before any outcome is finalized.

---

## Key Capabilities

1. **Multi-Source Dispute Investigation** — Queries separate mock JSON source stores (`transactions`, `receipts`, `promo_offers`, `merchant_logs`, `customer_profiles`) rather than a single flattened object.
2. **Bill vs. Promotional Offer Verification** — Rule-by-rule checks for validity dates, active status, participating merchant, eligible categories, minimum spend, discount caps, non-stacking rules, and partial-return clawback math.
3. **Conflict & Fraud Pattern Detection** — Flags bill-vs-charge mismatches, tampered invoice PDF metadata, duplicate pending auth holds, dispute velocity, shared device clusters, IP distance anomalies, and delivery contradictions.
4. **Explainable Recommendations & Confidence Scoring** — Every recommendation shows its exact weighted confidence factor breakdown and source citations.
5. **Dynamic Reassessment (`v1 → v2 → v3`)** — Attach new evidence (including one-click demo presets) to re-run the investigation and inspect a live **Before vs. After Diff** (recommendation shift, confidence delta, payout change, resolved/new conflicts).
6. **Human-in-the-Loop Approval Gate** — No decision is auto-finalized. Analysts explicitly approve, override, request info, or escalate with mandatory rationale logged to an immutable audit trail.

---

## Architecture

```text
frontend/   React + TypeScript + Vite + Tailwind CSS + Recharts + Lucide Icons
backend/    Python 3.12 + FastAPI + Pydantic v2
  data/seed/    Independent read-only JSON datasets
  data/state/   Local runtime persistence + one-click reset
  app/ai/       Pluggable AIProvider (LocalDeterministicProvider active; Gemini stub ready)
  app/services/ Promo verifier, conflict detector, pattern detector, scorer, diff engine, approvals
```

> **Local Development Only**: No paid cloud services, billing, or external APIs are configured. `GeminiProvider` in `backend/app/ai/gemini_provider.py` is a drop-in placeholder ready for `AI_PROVIDER=gemini` when Google Cloud event credits become available.

---

## Quick Start (Windows PowerShell)

### 1. Start the Backend API (`http://127.0.0.1:8000`)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`

### 2. Start the Frontend Dashboard (`http://localhost:5173`)

> Note: If PowerShell blocks `npm.ps1`, use `npm.cmd`. If Node reports a TLS certificate error (`UNABLE_TO_VERIFY_LEAF_SIGNATURE`), set `$env:NODE_OPTIONS='--use-system-ca'` before running `npm.cmd install`.

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Open `http://localhost:5173` in your browser.

---

## Curated Hackathon Demo Scenarios

| Case | Scenario | Initial Outcome |
| --- | --- | --- |
| `DSP-1001` | Missed `WELCOME20` promo discount on gateway capture | `APPROVE_REFUND` (`$24.00`) |
| `DSP-1002` | Expired `HOLIDAY35` + non-stackable `FLASH10` claim | `REJECT_CLAIM` (`$0.00`) |
| `DSP-1003` | **Star Live Demo**: "Item Not Received" with stalled tracking | `REQUEST_MORE_EVIDENCE` (low/mod confidence) → click **Add Evidence & Reassess** to test Signed Delivery Proof (`REJECT_CLAIM`) or Carrier Loss Notice (`APPROVE_REFUND $215.00`)! |
| `DSP-1004` | Duplicate charge view (1 settled + 1 pending 3DS auth hold) | `REQUEST_MORE_EVIDENCE` |
| `DSP-1005` | Altered PDF invoice exceeds ledger & POS + velocity cluster | `ESCALATE_FRAUD_REVIEW` |
| `DSP-1006` | Partial bundle return breaks `SAVE30` min spend threshold | `PARTIAL_REFUND` (`$65.00` after `$30.00` clawback) |

Use the **Reset Demo Data** button in the sidebar at any time to restore the clean seed state between pitches.

---

## Future Integration Notes (Not Configured Yet)

- **Gemini**: Install `google-genai`, set `AI_PROVIDER=gemini` and `GEMINI_API_KEY` in `backend/.env`, and implement the structured synthesis call in `backend/app/ai/gemini_provider.py`.
- **Google Cloud Run**: Configure `PORT`, `CORS_ORIGINS`, and `AI_PROVIDER` environment variables and swap `JsonStore` for Firestore or Cloud SQL.
