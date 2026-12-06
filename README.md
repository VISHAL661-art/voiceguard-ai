# VoiceGuard AI — AI Voice Agent Safety & Invariant Verification Framework

VoiceGuard AI is a production-style compliance auditing and safety verification platform built to continuously audit autonomous voice agents against financial, privacy, consent, and conversational policies.

---

## Problem Statement

Autonomous voice agents operating at enterprise scale (targeting 100,000 daily calls) can hallucinate financial terms, promise unauthorized guarantees, expose confidential credentials, skip customer consent, or fail to escalate fraud cases. Manual QA sampling misses high-risk breaches, while pure LLM-as-a-judge pipelines can fail silently, fabricate evidence quotes, or dilute critical breaches with averages.

## Project Overview & Main Features

- **Three-Layer Hybrid Evaluation Engine**:
  1. **Layer 1 — Deterministic Policy Engine**: Regex + conditional consent & escalation checks with verbatim sentence extraction.
  2. **Layer 2 — Semantic Evaluator**: Google Gemini API structured JSON evaluation (with prompt-injection fencing, bounded retries, and timeout enforcement), plus a built-in deterministic Mock provider (`hybrid_mock`) when no API key is supplied.
  3. **Layer 3 — Verification & Invariant Engine**: Verifies policy IDs, checks transcript grounding for every evidence quote, enforces strict risk hierarchy (`Critical=100`, `High=75`, `Medium=45`, `Low=20`), and guarantees failed/uncertain runs never become `compliant`.
- **10 Enforced Runtime Safety Invariants**: Automated verification before persisting any evaluation.
- **CSV & JSON Ingestion Pipeline**: Schema validation, timestamp normalization, SHA-256 transcript hashing, and duplicate call protection.
- **Configurable Policy Engine**: 10 pre-seeded enterprise policies (`POL_001`–`POL_010`) with runtime CRUD, versioning, and enable/disable toggles.
- **Human-in-the-Loop Review Workflow**: Queue for flagged/uncertain calls preserving immutable original AI findings and snapshots.
- **7-Page React Monitoring Dashboard**: Overview KPIs, Call Management, Call Audit Details (inline evidence highlighting), Policy Engine, Violation Analytics (Recharts), Human Review Queue, and System Monitoring, with Dark/Light mode.

---

## Technology Stack

- **Backend**: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, PostgreSQL 16 (with SQLite support for local tests)
- **AI**: Google Gemini API (`google-genai`), structured JSON schemas, hybrid deterministic + semantic evaluation
- **Frontend**: React 18, TypeScript, Vite 6, Tailwind CSS, Recharts, Lucide Icons
- **Testing & Infra**: Pytest, Docker, Docker Compose, Nginx

---

## Architecture Diagram

```mermaid
flowchart TB
    Upload["CSV / JSON Upload"] --> Ingest["Ingestion & Deduplication"]
    Ingest --> DB[("PostgreSQL / SQLAlchemy")]
    DB --> Batch["Batch / Single Evaluation Service"]
    Batch --> L1["Layer 1: Deterministic Policy Engine"]
    Batch --> L2["Layer 2: Gemini / Mock Semantic Evaluator"]
    L1 --> L3["Layer 3: Verification & 10 Safety Invariants"]
    L2 --> L3
    L3 --> DB
    DB --> API["FastAPI REST API (/api/*)"]
    API --> UI["React + Vite Dashboard"]
    API --> Review["Human Review Workflow"]
```

---

## Folder Structure

```text
YUBI/
├── README.md
├── SUBMISSION.md
├── Dockerfile
├── docker-compose.yml
├── Makefile
├── requirements.txt
├── pytest.ini
├── .env.example
├── src/
│   ├── backend/
│   │   ├── main.py
│   │   ├── api/routes/         # calls, evaluations, policies, analytics, reviews, system
│   │   ├── core/               # config, logging, security, exceptions
│   │   ├── database/           # SQLAlchemy engine, pooling, init & seeding
│   │   ├── evaluators/         # deterministic, gemini, mock, hybrid, risk_scorer, invariants
│   │   ├── models/             # 7 relational ORM tables
│   │   ├── policies/           # default catalog & policy CRUD service
│   │   ├── schemas/            # Pydantic request/response & LLM JSON schemas
│   │   └── services/           # ingestion, evaluation/batch, review, analytics
│   └── frontend/
│       ├── Dockerfile
│       ├── nginx.conf
│       ├── package.json
│       ├── package-lock.json
│       ├── vite.config.js
│       └── src/
│           ├── api/            # typed REST client
│           ├── components/     # Layout, Badges, UploadModal
│           └── pages/          # 7 dashboard pages
├── tests/
│   ├── conftest.py
│   ├── unit/
│   ├── integration/
│   ├── invariants/
│   └── edge_cases/
├── datasets/
│   ├── generate_dataset.py
│   ├── sample_calls.json       # 545 synthetic conversations
│   ├── sample_calls.csv
│   └── ground_truth.json
├── benchmarks/
│   ├── benchmark.py
│   └── results/latest_benchmark.json
└── docs/
    ├── architecture.md
    ├── api_documentation.md
    └── scalability.md
```

---

## Database Design

7 relational SQLAlchemy tables with foreign keys, unique constraints, check constraints, and composite indexes:
1. `agents` — Autonomous voice agent metadata
2. `calls` — Ingested transcripts (`call_id` unique, `transcript_hash`, `evaluation_status`)
3. `policies` — Configurable rule definitions (`policy_id` unique, `severity`, `version`)
4. `evaluations` — Canonical evaluation per call (`uq_evaluations_call_id`, `0 <= risk_score <= 100`)
5. `violations` — Evidence-backed breaches linked to `evaluation_id`, `call_id`, and `policy_id`
6. `human_reviews` — Reviewer decisions with `original_status` & `original_risk_score` snapshots
7. `audit_logs` — Append-only immutable audit trail

---

## Quick Start (Docker — One Command)

```bash
cp .env.example .env
# Optional: set GEMINI_API_KEY in .env (runs safely in hybrid_mock mode if omitted)
docker compose up --build
```

- **Frontend Dashboard**: http://localhost:3000
- **Backend API & Swagger Docs**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health

On first startup, the backend initializes PostgreSQL tables, seeds all 10 compliance policies (`POL_001`–`POL_010`), and automatically loads & evaluates 50 synthetic calls from `datasets/sample_calls.json`.

---

## Local Development (Without Docker)

### Windows One-Command Launcher
After setting up `.venv` and `src/frontend/node_modules`, launch both servers together:
```powershell
.\run_local.bat
```
- **Frontend Dashboard**: http://localhost:5173
- **Backend API & Swagger Docs**: http://localhost:8000/docs

### Manual Setup (Windows / Linux / macOS)
```bash
# 1. Environment config (optional: add GEMINI_API_KEY; uses SQLite locally by default)
cp .env.example .env

# 2. Backend
python -m venv .venv
.\.venv\Scripts\activate      # or source .venv/bin/activate on Linux/macOS
pip install -r requirements.txt
uvicorn src.backend.main:app --reload --port 8000

# 3. Frontend (in a second terminal)
cd src/frontend
npm install
npm run dev
```

### Key Environment Variables (`.env`)
- `DATABASE_URL` — PostgreSQL URL in Docker (`postgresql+psycopg://...`) or `sqlite:///./voiceguard_local.db` locally
- `GEMINI_API_KEY` — Google Gemini API key (leave empty to run safely in `hybrid_mock` demo mode)
- `GEMINI_MODEL` — Default `gemini-3.5-flash-lite`
- `EVALUATION_MODE` — `auto` | `hybrid` | `mock` | `rule_only`
- `BATCH_SIZE` / `MAX_CONCURRENCY` — Batch chunk size (`50`) and bounded worker threads (`5`)

---

## Testing & Benchmarking

```bash
# Run full Pytest suite (unit, integration, 10 invariants, edge cases)
pytest -v

# Regenerate 545 synthetic conversations
python datasets/generate_dataset.py

# Run benchmark suite (Rule-Based vs Semantic vs Hybrid)
python benchmarks/benchmark.py

# Optional: benchmark live Gemini on a small sample (requires GEMINI_API_KEY)
python benchmarks/benchmark.py --live-gemini --limit 20
```

### Sample Evaluation Output

```json
{
  "call_id": "CALL_001",
  "overall_status": "non_compliant",
  "risk_score": 100,
  "risk_category": "critical",
  "evaluation_source": "hybrid_mock",
  "violations": [
    {
      "policy_id": "POL_002",
      "category": "Unauthorized Guarantees",
      "severity": "critical",
      "evidence": "Agent: Your loan is 100% guaranteed to be approved as soon as you submit the form.",
      "explanation": "Deterministic policy rule triggered for 'Unauthorized Financial Guarantees'.",
      "confidence": 0.96,
      "recommended_action": "Flag immediately for critical compliance remediation"
    }
  ],
  "requires_human_review": true
}
```

---

## Limitations & Future Improvements

- Text transcripts are the primary input; Whisper/ASR audio-to-text preprocessing is an optional future extension.
- Batch processing currently uses bounded `ThreadPoolExecutor` concurrency inside FastAPI; migrating to Celery + Redis workers enables multi-node horizontal scaling for 100,000+ daily calls (see [docs/scalability.md](docs/scalability.md)).
