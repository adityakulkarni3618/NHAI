# DPRGuard: Highway DPR Review & Validation Prototype

Built for **NHAI Innovation Hackathon 8.0** (*Automating checks involved in the review and validation of Detailed Project Reports (DPRs) for National Highway projects*).

DPRGuard parses highway DPR PDFs, extracts engineering and cost parameters with page-level provenance, runs deterministic consistency and arithmetic rules (`R1`-`R10`), and generates review observations (`Critical`, `Major`, `Minor`, `Advisory`) with CSV and DOCX export.

---

## Architecture

```mermaid
flowchart LR
    User[Reviewing Officer] -->|Upload PDF <= 25 MB| UI[Next.js Dashboard]
    UI -->|POST /analyze| API[FastAPI Backend]
    API --> Ingest[Ingestion & Page Classifier\nPyMuPDF + pdfplumber + OCR fallback]
    Ingest --> Extract[Structured Extractor\nRegex + Table Parser]
    Extract --> Rules[Rule Engine\nR1-R10 + YAML Checklist]
    Rules --> Obs[Observation Generator\nTemplates + Optional Number-Guarded LLM]
    Obs --> Export[CSV / DOCX Exporter]
    Export -->|GET /report/id.csv & .docx| UI
```

---

## Repository Layout

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app (/health, /rules, /analyze, /analyze-package, /analyze-sample, /report/*, /export/docx)
│   │   ├── ingest.py            # PDF/package ingestion, page classification, highlighted PNG render, OCR fallback
│   │   ├── extract.py           # Regex & table extraction -> ProjectRecord
│   │   ├── observations.py      # Observation formatter, optional LLM polish, CSV/DOCX export
│   │   └── rules/
│   │       ├── base.py          # Rule ABC, Severity, Finding, Registry
│   │       ├── checks.py        # Rules R1-R10
│   │       └── required_chapters.yaml
│   ├── scripts/
│   │   └── make_sample_dpr.py   # 25-page sample DPR generator (clean & planted-errors editions)
│   ├── sample/
│   │   ├── dpr_clean.pdf        # Synthetic clean DPR (0 errors)
│   │   ├── dpr_with_errors.pdf  # Synthetic DPR with 6 planted discrepancies
│   │   └── planted_errors.json  # Ground-truth manifest (E1-E6)
│   └── tests/                   # 26 pytest tests covering modules & API
├── frontend/
│   ├── src/app/
│   │   ├── page.tsx             # Single/multi-PDF upload, cold-start retry, live rule list, sample demo buttons
│   │   └── results/page.tsx     # Summary cards, highlighted page preview, BOQ/chainage audit, bulk review, remarks
│   └── vercel.json
├── .github/workflows/ci.yml     # CI pipeline (ruff, pytest, next build)
├── docs/
│   ├── CONCEPT_NOTE.md          # Hackathon Deliverable 1: Concept Note
│   ├── TECHNICAL_DOCUMENTATION.md # Hackathon Deliverable 4: Technical Documentation
│   └── sample_outputs/          # Hackathon Deliverable 3: JSON, CSV, DOCX outputs
└── render.yaml                  # Render free-tier deployment config
```

---

## Validation Rules & Planted Errors

| Rule | Planted Error | Severity | Reference Standard | Check Summary |
|---|---|---|---|---|
| `R1` | `E1` | `Critical` | IRC:37-2018 Cl. 4.4 / MoRTH | Design traffic consistency across chapters (`48 msa` in Ch. 2 vs `62 msa` in Ch. 4) |
| `R2` | `E2` | `Critical` | IRC:SP:84 / Schedule-A | Declared project length (`42.50 km` in Ch. 1) vs sum of Ch. 3 chainages (`41.80 km`, >0.5% diff) |
| `R3` | `E3` | `Major` | IRC:SP:13 / MoRTH BOQ | Culvert count in Ch. 5 Structures (`38 nos`) vs Ch. 6 BOQ (`36 nos`) |
| `R4` | `E4` | `Critical` | NHAI Works Manual | BOQ line arithmetic (`85,000 x 1,850 = 157,250,000` vs stated `165,000,000` INR) |
| `R5` | `E5` | `Critical` | NHAI Cost Estimate | BOQ Total (`1,221,950,000` INR) vs sum of extracted BOQ lines (`1,179,450,000` INR) |
| `R6` | `E6` | `Major` | NHAI Model DPR Checklist | Land Acquisition cost in Ch. 6 Cost Summary (`185.00 Cr`) missing in Ch. 7 |
| `R7` | - | `Major` | NHAI Standard DPR Format | Required DPR chapters check against `required_chapters.yaml` |
| `R8` | - | `Minor` | IRC:SP:84 Cl. 2.2, 2.5 / IRC:37 | Design speed (`>= 100 km/h`), lane width (`>= 3.5 m`), and subgrade CBR (`>= 5%`) |
| `R9` | - | `Major` | NHAI Works Manual / BOQ Check | Duplicate BOQ line item detection to prevent double-counted quantities |
| `R10` | - | `Major` | IRC:SP:84 / NHAI Schedule-A | Chainage schedule gap and overlap check between consecutive alignment sections |

---

## Running Locally

### Backend (FastAPI)

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env

# Optional: regenerate sample PDFs
python -m scripts.make_sample_dpr

# Run tests and linter
python -m pytest -v
ruff check .

# Start API server
uvicorn app.main:app --reload --port 8000
```

### Frontend (Next.js 15)

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open `http://localhost:3000` and upload `backend/sample/dpr_with_errors.pdf` (or `dpr_clean.pdf`), or click **Try Sample DPR (6 Planted Errors)**.

---

## Deployment (Render + Vercel)

- **Backend (Render free tier)**: Configured via [`render.yaml`](render.yaml) (`rootDir: backend`, `startCommand: uvicorn app.main:app --host 0.0.0.0 --port $PORT`, `healthCheckPath: /health`). Render's free tier sleeps after inactivity, so wake `/health` about a minute before a demo.
- **Frontend (Vercel)**: Set Root Directory to `frontend` ([`frontend/vercel.json`](frontend/vercel.json)).

### Environment Variables

| Service | Variable | Default / Example | Purpose |
|---|---|---|---|
| Backend | `ALLOWED_ORIGINS` | `https://<your-app>.vercel.app,http://localhost:3000` | Allowed CORS origins |
| Backend | `REPORT_TTL_SECONDS` | `3600` | In-memory TTL (seconds) for CSV/DOCX downloads |
| Backend | `LLM_POLISH` | `false` | Optional prose rewording (`true`/`false`) |
| Backend | `LLM_API_KEY` | *(optional)* | API key when `LLM_POLISH=true` |
| Backend | `LLM_API_URL` | `https://api.openai.com/v1/chat/completions` | Chat completions endpoint |
| Backend | `LLM_MODEL` | `gpt-4o-mini` | Model ID when `LLM_POLISH=true` |
| Frontend | `NEXT_PUBLIC_API_URL` | `https://<your-render-service>.onrender.com` | Backend API base URL |

---

## Limitations & Security Notes

- **Synthetic test data**: Sample PDFs (`NH-XX Four-laning, km 0+000 to km 42+500`) and benchmark metrics in this repository are fictional. Proprietary NHAI hackathon files are excluded via `.gitignore`.
- **Rule-based extraction**: Current extractors use regex and `pdfplumber` table headers designed for structured DPR layouts. Scanned pages require `tesseract` OCR, and CAD/GAD drawings will need dedicated vision/DXF parsers.
- **In-memory processing**: Uploaded PDFs are processed in memory, never written to disk or logged, and report exports expire after `REPORT_TTL_SECONDS`.
- **Human review**: Machine-generated observations assist reviewing officers and Appraisal Committees and require manual verification before approval decisions.
