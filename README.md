# DPRGuard — Automated Highway DPR Review & Validation Prototype

Built for **NHAI Innovation Hackathon 8.0** (*Automating checks involved in the review and validation of Detailed Project Reports (DPRs) for National Highway projects*).

DPRGuard ingests highway DPR PDFs, extracts structured engineering and financial parameters with exact page-level provenance, executes deterministic consistency and arithmetic rules (`R1`–`R7`), and generates evidence-linked review observations (`Critical`, `Major`, `Minor`, `Advisory`) for NHAI reviewing officers with CSV and DOCX export.

---

## Architecture

```mermaid
flowchart LR
    User[NHAI Reviewing Officer] -->|Upload PDF <= 25 MB| UI[Next.js Reviewer Dashboard]
    UI -->|POST /analyze| API[FastAPI Backend]
    API --> Ingest[Ingestion & Page Classifier\nPyMuPDF + pdfplumber + OCR fallback]
    Ingest --> Extract[Structured Extractor\nRegex + Table Parser]
    Extract --> Rules[Deterministic Rule Engine\nR1-R7 + YAML Checklist]
    Rules --> Obs[Observation Generator\nTemplates + Optional Number-Guarded LLM]
    Obs --> Export[CSV / DOCX Exporter]
    Export -->|GET /report/id.csv & .docx| UI
```

---

## Repository Structure

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app (/health, /analyze, /analyze-sample, /report/*)
│   │   ├── ingest.py            # PDF ingestion, page classification, OCR fallback, chapter map
│   │   ├── extract.py           # Deterministic regex & table extraction -> ProjectRecord
│   │   ├── observations.py      # Observation formatter, number-guarded LLM polish, CSV/DOCX export
│   │   └── rules/
│   │       ├── base.py          # Rule ABC, Severity, Finding, Registry
│   │       ├── checks.py        # Rules R1-R7
│   │       └── required_chapters.yaml
│   ├── scripts/
│   │   └── make_sample_dpr.py   # Synthetic 25-page DPR generator (clean & planted-errors editions)
│   ├── sample/
│   │   ├── dpr_clean.pdf        # Synthetic clean DPR (0 errors)
│   │   ├── dpr_with_errors.pdf  # Synthetic DPR with 6 planted discrepancies
│   │   └── planted_errors.json  # Ground-truth manifest of planted errors E1-E6
│   └── tests/                   # 17 pytest tests covering all modules & API
├── frontend/
│   ├── src/app/
│   │   ├── page.tsx             # Drag-and-drop PDF upload + sample demo triggers
│   │   └── results/page.tsx     # Summary cards, filterable table, evidence panel, Accept/Edit/Reject
│   └── vercel.json
├── docs/
│   ├── CONCEPT_NOTE.md          # Hackathon Deliverable 1: Concept Note
│   ├── TECHNICAL_DOCUMENTATION.md # Hackathon Deliverable 4: Technical Documentation
│   └── sample_outputs/          # Hackathon Deliverable 3: Real JSON, CSV, DOCX outputs
└── render.yaml                  # Render free-tier deployment blueprint for backend
```

---

## Validation Rules & Planted Errors Caught

| Rule | Planted Error | Severity | Reference Standard | Description |
|---|---|---|---|---|
| `R1` | `E1` | `Critical` | IRC:37-2018 Cl. 4.4 / MoRTH | Design traffic mismatch across chapters (`48 msa` in Ch. 2 vs `62 msa` in Ch. 4) |
| `R2` | `E2` | `Critical` | IRC:SP:84 / Schedule-A | Declared project length (`42.50 km` in Ch. 1) vs sum of Ch. 3 chainages (`41.80 km`, >0.5% diff) |
| `R3` | `E3` | `Major` | IRC:SP:13 / MoRTH BOQ | Culvert count in Ch. 5 Structures (`38 nos`) vs Ch. 6 BOQ (`36 nos`) |
| `R4` | `E4` | `Critical` | NHAI Works Manual | BOQ line arithmetic error (`85,000 x 1,850 = 157,250,000` vs stated `165,000,000` INR) |
| `R5` | `E5` | `Critical` | NHAI Cost Estimate Integrity | BOQ Total (`1,221,950,000` INR) != sum of extracted BOQ lines (`1,179,450,000` INR) |
| `R6` | `E6` | `Major` | NHAI Model DPR Checklist | Land Acquisition cost in Ch. 6 Cost Summary (`185.00 Cr`) missing in Ch. 7 |
| `R7` | — | `Major` | NHAI Standard DPR Format | Required DPR chapters completeness check against `required_chapters.yaml` |

---

## Running Locally with Sample PDFs

### 1. Backend (FastAPI)

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env

# Optional: regenerate synthetic sample PDFs
python -m scripts.make_sample_dpr

# Run all 17 tests & linter
python -m pytest -v
ruff check .

# Start API server
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (Next.js 15)

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open `http://localhost:3000`. You can either drag-and-drop `backend/sample/dpr_with_errors.pdf` (or `dpr_clean.pdf`) or click **Try Sample DPR (6 Planted Errors)** directly in the UI.

---

## Deployment (Render + Vercel)

### Backend on Render (Free Tier)
- Blueprint file: [`render.yaml`](render.yaml)
- Root Directory: `backend`
- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Health Check Path: `/health`

> **Note:** Render's free tier spins down after inactivity. Open the backend `/health` URL ~60 seconds before a live demo or judging session.

### Frontend on Vercel
- Root Directory: `frontend`
- Config: [`frontend/vercel.json`](frontend/vercel.json)
- Build Command: `npm run build`

### Environment Variables

| Service | Variable | Default / Example | Purpose |
|---|---|---|---|
| Backend | `ALLOWED_ORIGINS` | `https://<your-app>.vercel.app,http://localhost:3000` | Comma-separated CORS origins |
| Backend | `REPORT_TTL_SECONDS` | `3600` | In-memory TTL (seconds) for CSV/DOCX exports |
| Backend | `LLM_POLISH` | `false` | Optional number-guarded prose rewording (`true`/`false`) |
| Backend | `LLM_API_KEY` | *(optional)* | API key when `LLM_POLISH=true` |
| Backend | `LLM_API_URL` | `https://api.openai.com/v1/chat/completions` | OpenAI-compatible chat endpoint |
| Backend | `LLM_MODEL` | `gpt-4o-mini` | Model name for optional polishing |
| Frontend | `NEXT_PUBLIC_API_URL` | `https://<your-render-service>.onrender.com` | Backend base URL |

---

## Limitations & Security Notes

- **Synthetic Data Only**: All sample PDFs (`NH-XX Four-laning, km 0+000 to km 42+500`) and benchmark metrics in this repository are **100% fictional**. No real or proprietary NHAI DPR documents are included in this public repository.
- **Rule-Based Extraction**: The prototype uses deterministic regex and `pdfplumber` table extraction. Arbitrary external DPR formats, handwritten tables, or CAD drawings (`GADs`) require layout-specific adapters and OCR (`tesseract`) / vision models in production.
- **Non-Persistent In-Memory Store**: Uploaded documents are processed in memory and never written to disk or logged; generated observation reports expire after `REPORT_TTL_SECONDS` (and are cleared on server restart).
- **Human-in-the-Loop Appraisal**: Machine-generated observations assist—and never replace—NHAI Principal/Domain Experts and Appraisal Committees.
