# Scalability & 100,000 Daily Calls Architecture

## Target Workload Analysis

Auditing **100,000 daily calls** averages ~1.16 calls/second sustained, with typical business-hour peaks around **5–10 calls/second** (400k–600k calls/hour burst capacity if post-call batch dumps arrive simultaneously).

## Current Implementation Foundations

1. **Bounded Concurrency & Batching (`src/backend/services/evaluation_service.py`)**:
   `run_batch_evaluation` processes configurable `BATCH_SIZE` chunks using `ThreadPoolExecutor(max_workers=MAX_CONCURRENCY)` to overlap I/O latency across LLM calls while isolating individual call failures.
2. **Database Connection Pooling & Indexing (`src/backend/database/session.py`, `entities.py`)**:
   Configured SQLAlchemy `QueuePool` (`DB_POOL_SIZE=10`, `DB_MAX_OVERFLOW=20`, `pool_pre_ping=True`) with composite indexes on `(agent_id, evaluation_status)`, `(requires_human_review, overall_status)`, and `(policy_id, severity)`.
3. **Duplicate Request Protection**:
   `UniqueConstraint("call_id", name="uq_evaluations_call_id")` plus `IntegrityError` recovery guarantees idempotency under concurrent retries.

## Production Scaling Path to 100k+ Daily Calls

- **Horizontal API Scaling**: FastAPI is stateless behind Nginx/an L7 load balancer; multiple Uvicorn/Gunicorn workers scale horizontally.
- **Queue-Based Worker Architecture (Celery + Redis / RabbitMQ)**: The evaluation service cleanly separates transcript evaluation from HTTP ingestion. In production, `POST /api/calls/upload` enqueues `call_id`s onto Redis/Celery queues while dedicated worker pods execute Layer 1–3 evaluation asynchronously.
- **LLM API Limits & Tiered Triage**:
  - Deterministic Layer 1 runs in ~1.5 ms locally with zero external API quota cost.
  - Critical deterministic hits can immediately flag non-compliance and optionally skip or prioritize semantic review under Gemini rate-limit pressure, using token-bucket throttling and bounded exponential backoff.
- **Database Scaling**: Read replicas serve heavy `/api/analytics/*` dashboard queries while the primary PostgreSQL node handles transactional inserts; monthly range partitioning on `calls(call_timestamp)` and `audit_logs(created_at)` keeps index footprints small.
- **Caching Opportunities**: Active `policies` (10–50 rows) change infrequently and can be cached in-memory/Redis with version invalidation; overview KPI aggregations can be cached with a 15–30 second TTL.
