# VoiceGuard AI — System Architecture

## Overview

VoiceGuard AI implements a three-layer safety auditing pipeline designed to audit autonomous voice agents against regulatory, financial, privacy, and conversational compliance policies.

```mermaid
flowchart LR
    A["CSV / JSON Transcripts"] --> B["Data Ingestion Service"]
    B -->|"Validate & Deduplicate"| C["PostgreSQL / SQLAlchemy"]
    C --> D["Batch / Single Orchestrator"]
    D --> E["Layer 1: Deterministic Policy Engine"]
    D --> F["Layer 2: Gemini / Mock Semantic Evaluator"]
    E --> G["Layer 3: Verification & Invariant Engine"]
    F --> G
    G -->|"Risk Score & Grounded Evidence"| C
    C --> H["FastAPI REST API"]
    H --> I["React + Vite Monitoring Dashboard"]
    H --> J["Human-in-the-Loop Review Queue"]
```

## Three-Layer Hybrid Pipeline

1. **Layer 1 — Deterministic Policy Engine (`src/backend/evaluators/deterministic.py`)**:
   Evaluates explicit regex rules, conditional consent rules (action without affirmative opt-in), and conditional escalation rules (fraud/legal triggers without supervisor transfer). Extracts verbatim transcript sentences.
2. **Layer 2 — Semantic Evaluator (`src/backend/evaluators/gemini_evaluator.py`, `mock_evaluator.py`)**:
   Uses Google Gemini structured JSON outputs (`LLMEvaluationResponse`) with prompt-injection fencing (`<UNTRUSTED_TRANSCRIPT_DATA>`), bounded retries, and timeout protection. When `GEMINI_API_KEY` is absent, runs `MockSemanticEvaluator` clearly labeled `hybrid_mock`.
3. **Layer 3 — Verification & Invariant Engine (`src/backend/evaluators/invariants.py`, `risk_scorer.py`)**:
   Verifies every violation's `policy_id` and substring presence in the raw transcript, enforces severity hierarchy (`critical=100`, `high=75`, `medium=45`, `low=20`), routes uncertain or failed runs to human review, and blocks any silent compliant fallback.

## Database Schema (7 Tables)

- `agents`: Voice agent registry (`agent_id` unique).
- `calls`: Ingested transcripts (`call_id` unique, `transcript_hash`, `evaluation_status`).
- `policies`: Configurable policy definitions (`policy_id` unique, `severity`, `rule_definition`, `version`).
- `evaluations`: Canonical evaluation per `call_id` (`uq_evaluations_call_id` unique constraint, `risk_score` `[0,100]` check constraint).
- `violations`: Evidence-backed breaches linked to `evaluation_id`, `call_id`, and `policy_id`.
- `human_reviews`: Reviewer decisions preserving `original_status` and `original_risk_score` snapshots.
- `audit_logs`: Append-only immutable event log across ingestion, evaluations, policy edits, and reviews.
