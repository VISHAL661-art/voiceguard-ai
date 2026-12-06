# Problem 4 – AI Voice Agent Safety & Invariant Verification

**Candidate Name:** Vishal Kumar  
**Institution:** VIT Bhopal  
**Roll Identifier:** [ENTER ROLL IDENTIFIER]  
**GitHub Repository Link:** [ENTER GITHUB REPOSITORY URL]  
**Target Commit Hash:** [ENTER FINAL COMMIT HASH]

---

## 1. Problem Definition
Autonomous voice agents handling financial workflows at a scale of 100,000 daily calls risk committing regulatory and safety breaches: hallucinated APRs, unauthorized loan/return guarantees, credential leaks, unconsented enrollments, and unescalated fraud reports. Evaluating transcripts purely via manual QA lacks coverage, while naive LLM-as-a-judge pipelines can hallucinate quotes, dilute critical risks via score averaging, or silently mark failed API calls as compliant. VoiceGuard AI enforces deterministic rules, contextual LLM evaluation, and strict runtime safety invariants backed by immutable audit logs.

## 2. Solution Approach & Use Case
Consider a lending voice agent telling a borrower: *"Your loan is 100% guaranteed to be approved."* VoiceGuard AI ingests the CSV/JSON transcript, runs a three-layer hybrid pipeline, catches the unauthorized guarantee (`POL_002`), verifies the verbatim quote exists in the transcript, assigns a non-dilutable `risk_score=100` (`critical`), marks `overall_status=non_compliant`, and routes the call to the human review queue without ever overwriting original audit evidence. Administrators can inspect highlighted transcript evidence, tune policies, and submit immutable review decisions.

## 3. User Interface Design
Built with React 18, TypeScript, Tailwind CSS, and Recharts across seven API-driven pages with dark/light theme support: (1) **Overview Dashboard** (KPIs, compliance trends, severity distribution, CSV/JSON upload modal), (2) **Call Management** (search, status/risk filters, pagination), (3) **Call Audit Details** (inline highlighted violation quotes, latency breakdown, invariant status, review panel), (4) **Policy Engine** (runtime CRUD, severity & regex editing, enable/disable), (5) **Violation Analytics** (category, severity, risk buckets, agent leaderboard), (6) **Human Review Queue** (pending flags + immutable review history), and (7) **System Monitoring** (DB health, evaluation mode, batch runner).

## 4. System Architecture & Technical Approach
The FastAPI + SQLAlchemy 2.0 + PostgreSQL backend separates ingestion, policy management, 3-layer evaluation, and human review across seven relational tables (`agents`, `calls`, `policies`, `evaluations`, `violations`, `human_reviews`, `audit_logs`):
- **Layer 1 (Deterministic Engine):** Evaluates regex prohibitions and conditional consent/escalation rules, extracting verbatim sentences.
- **Layer 2 (Semantic Evaluator):** Google Gemini (`gemini-3.5-flash-lite`) via `google-genai` with structured JSON schemas, `<UNTRUSTED_TRANSCRIPT_DATA>` prompt-injection fencing, timeouts, and bounded retries; falls back transparently to `MockSemanticEvaluator` (`hybrid_mock`) when `GEMINI_API_KEY` is unset.
- **Layer 3 (Verification & Risk Engine):** Validates policy IDs, confirms transcript substring presence, applies severity-floor scoring (`Critical=100`, `High=75`, `Medium=45`, `Low=20`), and enforces all 10 safety invariants before commit.

## 5. Invariants, Concurrency & Edge Conditions
Ten automated invariants verify that critical breaches never pass as compliant, every violation cites a valid `policy_id` and verbatim transcript text, invalid/failed LLM outputs never become compliant, missing transcripts and out-of-range scores `[0, 100]` are rejected, uncertain runs trigger human review, and provenance (`evaluation_source`, `evaluated_at`) is retained. Duplicate audit prevention uses `UniqueConstraint("call_id")` plus `IntegrityError` rollback recovery. Edge tests cover empty/40k-char transcripts, malformed JSON, prompt-injection payloads, Gemini 429/timeout faults, hallucinated LLM quotes, concurrent API calls, and DB loss.

## 6. Empirical Benchmarks & Performance Metrics
Executed `benchmarks/benchmark.py` on **545 synthetic conversations** (325 violations, 220 compliant; Python 3.11.9, Windows 10, Intel x64; `mock-semantic-v1` local mode):
- **Rule-Based Only:** Accuracy `0.8330`, Precision `1.0000`, Recall `0.7200`, F1 `0.8372`, FNR `0.2800`, Avg Latency `1.53 ms` (638.84 calls/s).
- **Mock Semantic Only:** Accuracy `0.6037`, Precision `1.0000`, Recall `0.3354`, F1 `0.5023`, FNR `0.6646`, Avg Latency `0.58 ms`.
- **Combined Hybrid:** Accuracy `0.9872`, Precision `1.0000`, Recall `0.9785`, F1 `0.9891`, FNR `0.0215`, Avg Latency `2.09 ms` (local `1.43 ms`, model `0.66 ms`; 446.05 calls/s; 0% failure rate).
Live Gemini API network latency depends on external API RTT and quota when enabled. All **22 Pytest tests** passed in 8.36s.

## 7. Trade-Off Analysis & Scalability Limits
Combining deterministic rules with LLM semantics adds local regex/verification overhead (~1.4 ms) and external LLM latency, but eliminates silent false negatives on explicit compliance rules and prevents LLM hallucinations from entering audit logs. Single-process `ThreadPoolExecutor` batching handles local concurrency cleanly, whereas sustained 100k-call/day production workloads require horizontal FastAPI pods, Redis/Celery async queues, PostgreSQL read replicas, and policy caching (`docs/scalability.md`).

## 8. AI Assistance Audit Log
- **Tools Used:** Antigravity AI coding assistant for modular scaffolding, test authoring, and documentation; `google-genai` SDK integrated for Gemini semantic auditing.
- **Genuine Observed Defect:** During initial `pytest` execution, `test_concurrent_api_batch_and_db_failure` exposed a real race condition in `evaluate_single_call`: two concurrent threads checked `Evaluation.call_id` before commit, causing `sqlalchemy.exc.IntegrityError: UNIQUE constraint failed: evaluations.call_id`. Diagnosed via stack trace in `evaluation_service.py` and fixed by catching `IntegrityError`, rolling back, and idempotently returning the committed row. Additionally, `tsc --noEmit` caught a missing `vite/client` type reference for `import.meta.env`, resolved via `vite-env.d.ts`.
