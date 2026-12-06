# VoiceGuard AI — REST API Documentation

Interactive OpenAPI / Swagger UI is available at `http://localhost:8000/docs`.

## Calls & Ingestion
- `POST /api/calls/upload` — Upload calls via multipart `.csv` / `.json` file or JSON body (`{"calls": [...]}`). Validates call IDs, timestamps, non-empty transcripts, and deduplicates existing `call_id`s.
- `GET /api/calls` — Paginated list with `page`, `page_size`, `search`, `agent_id`, `status`, `risk_category`, `sort_by`, `sort_order`.
- `GET /api/calls/{call_id}` — Full transcript, agent details, evaluation, violations, and human review history.
- `DELETE /api/calls/{call_id}` — Remove call and cascaded audit records.

## Evaluations
- `POST /api/evaluations/run/{call_id}?force_reevaluate=false` — Run hybrid evaluation on a call (idempotent by default).
- `POST /api/evaluations/batch` — Evaluate pending or specified `call_ids` with bounded concurrency (`{"only_pending": true, "batch_size": 50}`).
- `GET /api/evaluations` — List evaluations with `status`, `requires_review`, `limit`, `offset`.
- `GET /api/evaluations/{evaluation_id}` — Fetch single evaluation detail.

## Policies
- `GET /api/policies` — List all configured compliance policies (`enabled_only` optional).
- `POST /api/policies` — Create a new policy.
- `PUT /api/policies/{policy_id}` — Update description, severity, patterns, or `enabled` flag (increments `version`).
- `DELETE /api/policies/{policy_id}` — Delete unused policy or soft-disable if referenced by historical violations.

## Analytics & Reviews
- `GET /api/analytics/overview` — KPI summary metrics.
- `GET /api/analytics/violations` — Category, severity, and risk-score bucket distributions.
- `GET /api/analytics/agents` — Per-agent compliance and violation breakdown.
- `GET /api/analytics/trends` — Daily compliance vs violation trends.
- `GET /api/reviews/pending` — Evaluations requiring human review.
- `POST /api/reviews/{evaluation_id}` — Submit human review (`approved`, `rejected`, `escalated`, `needs_clarification`).
- `GET /api/reviews/history` — Chronological human review audit trail.

## System
- `GET /health` — Database connectivity and health check.
- `GET /api/system/status` — Mode (`hybrid_mock` / `hybrid` / `rule_only`), latency, counts, and worker configuration.
