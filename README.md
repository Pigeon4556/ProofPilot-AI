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
