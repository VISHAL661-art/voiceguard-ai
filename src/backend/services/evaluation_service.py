"""Evaluation orchestration, persistence, duplicate protection, and batch processing."""

from __future__ import annotations

import logging
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from src.backend.core.config import Settings, get_settings
from src.backend.core.exceptions import NotFoundError
from src.backend.evaluators.hybrid import HybridEvaluationEngine, HybridEvaluationResult
from src.backend.models.entities import AuditLog, Call, Evaluation, Policy, Violation
from src.backend.schemas.models import BatchEvaluateResponse

logger = logging.getLogger(__name__)


def _persist_evaluation_result(
    db: Session,
    call: Call,
    result: HybridEvaluationResult,
    *,
    existing: Evaluation | None = None,
    actor: str = "evaluation_engine",
) -> Evaluation:
    """Persist or idempotently update the canonical Evaluation for a Call."""
    if existing is None:
        evaluation = Evaluation(
            evaluation_id=f"EVAL_{uuid.uuid4().hex[:12].upper()}",
            call_id=call.call_id,
            overall_status=result.overall_status,
            risk_score=result.risk_score,
            risk_category=result.risk_category,
            evaluation_source=result.evaluation_source,
            model_name=result.model_name,
            summary=result.summary,
            requires_human_review=result.requires_human_review,
            latency_ms=result.latency_ms,
            rule_latency_ms=result.rule_latency_ms,
            llm_latency_ms=result.llm_latency_ms,
            invariant_passed=result.invariant_passed,
            invariant_notes=result.invariant_notes,
            error_message=result.error_message,
            evaluated_at=result.evaluated_at,
        )
        db.add(evaluation)
        db.flush()
        action = "evaluation_completed"
    else:
        evaluation = existing
        evaluation.overall_status = result.overall_status
        evaluation.risk_score = result.risk_score
        evaluation.risk_category = result.risk_category
        evaluation.evaluation_source = result.evaluation_source
        evaluation.model_name = result.model_name
        evaluation.summary = result.summary
        evaluation.requires_human_review = result.requires_human_review
        evaluation.latency_ms = result.latency_ms
        evaluation.rule_latency_ms = result.rule_latency_ms
        evaluation.llm_latency_ms = result.llm_latency_ms
        evaluation.invariant_passed = result.invariant_passed
        evaluation.invariant_notes = result.invariant_notes
        evaluation.error_message = result.error_message
        evaluation.evaluated_at = result.evaluated_at
        evaluation.violations.clear()
        db.flush()
        action = "evaluation_rerun"

    for v in result.violations:
        evaluation.violations.append(
            Violation(
                evaluation_id=evaluation.evaluation_id,
                call_id=call.call_id,
                policy_id=v.policy_id,
                category=v.category,
                severity=v.severity,
                evidence=v.evidence,
                explanation=v.explanation,
                confidence=v.confidence,
                detection_layer=v.detection_layer,
                recommended_action=v.recommended_action,
            )
        )

    call.evaluation_status = (
        "failed"
        if result.overall_status == "failed"
        else ("needs_review" if result.requires_human_review else "completed")
    )

    db.add(
        AuditLog(
            event_id=f"EVT_{uuid.uuid4().hex[:12].upper()}",
            entity_type="evaluation",
            entity_id=evaluation.evaluation_id,
            action=action,
            actor=actor,
            evaluation_source=result.evaluation_source,
            details={
                "call_id": call.call_id,
                "overall_status": result.overall_status,
                "risk_score": result.risk_score,
                "violation_count": len(result.violations),
                "invariant_passed": result.invariant_passed,
            },
        )
    )
    db.commit()
    db.refresh(evaluation)
    return evaluation


def evaluate_single_call(
    db: Session,
    call_id: str,
    *,
    force_reevaluate: bool = False,
    engine: HybridEvaluationEngine | None = None,
    settings: Settings | None = None,
    actor: str = "api",
) -> tuple[Evaluation, bool]:
    """
    Evaluate a single call transcript.

    Returns (Evaluation, skipped_duplicate).
    Enforces Invariant #5: duplicate evaluation calls return existing evaluation
    without creating duplicate audit records unless force_reevaluate=True.
    """
    call = db.scalar(select(Call).where(Call.call_id == call_id))
    if call is None:
        raise NotFoundError(f"Call '{call_id}' not found.")

    existing = db.scalar(
        select(Evaluation)
        .options(selectinload(Evaluation.violations), selectinload(Evaluation.human_reviews))
        .where(Evaluation.call_id == call_id)
    )
    if existing is not None and not force_reevaluate:
        return existing, True

    policies = list(db.scalars(select(Policy).order_by(Policy.policy_id.asc())).all())
    eval_engine = engine or HybridEvaluationEngine(settings=settings or get_settings())

    result = eval_engine.evaluate_call(
        call_id=call.call_id,
        transcript_text=call.transcript_text,
        policies=policies,
    )
    try:
        saved = _persist_evaluation_result(db, call, result, existing=existing, actor=actor)
    except IntegrityError:
        # Concurrent worker committed the canonical evaluation first; rollback and return it idempotently.
        db.rollback()
        winner = db.scalar(
            select(Evaluation)
            .options(selectinload(Evaluation.violations), selectinload(Evaluation.human_reviews))
            .where(Evaluation.call_id == call_id)
        )
        if winner is None:
            raise
        return winner, True

    # Reload with relationships for clean serialization
    reloaded = db.scalar(
        select(Evaluation)
        .options(selectinload(Evaluation.violations), selectinload(Evaluation.human_reviews))
        .where(Evaluation.evaluation_id == saved.evaluation_id)
    )
    assert reloaded is not None
    return reloaded, False


def run_batch_evaluation(
    db: Session,
    *,
    call_ids: list[str] | None = None,
    only_pending: bool = True,
    force_reevaluate: bool = False,
    batch_size: int | None = None,
    engine: HybridEvaluationEngine | None = None,
    settings: Settings | None = None,
    actor: str = "batch_worker",
) -> BatchEvaluateResponse:
    """
    Process a batch of calls with bounded concurrency, duplicate protection, and failure isolation.
    """
    cfg = settings or get_settings()
    limit = batch_size or cfg.batch_size
    start = time.perf_counter()

    stmt = select(Call).order_by(Call.call_timestamp.asc())
    if call_ids:
        stmt = stmt.where(Call.call_id.in_(call_ids))
    elif only_pending and not force_reevaluate:
        stmt = stmt.where(Call.evaluation_status == "pending")
    stmt = stmt.limit(limit)

    target_calls = list(db.scalars(stmt).all())
    if not target_calls:
        return BatchEvaluateResponse(
            requested_count=len(call_ids) if call_ids else 0,
            evaluated_count=0,
            skipped_duplicates=0,
            failed_count=0,
            evaluation_ids=[],
            failures=[],
            duration_ms=round((time.perf_counter() - start) * 1000.0, 3),
        )

    policies = list(db.scalars(select(Policy).order_by(Policy.policy_id.asc())).all())
    existing_evals = {
        ev.call_id: ev
        for ev in db.scalars(
            select(Evaluation)
            .options(selectinload(Evaluation.violations))
            .where(Evaluation.call_id.in_([c.call_id for c in target_calls]))
        ).all()
    }

    eval_engine = engine or HybridEvaluationEngine(settings=cfg)

    to_compute: list[Call] = []
    skipped_duplicates = 0
    evaluation_ids: list[str] = []

    for call in target_calls:
        if call.call_id in existing_evals and not force_reevaluate:
            skipped_duplicates += 1
            evaluation_ids.append(existing_evals[call.call_id].evaluation_id)
        else:
            to_compute.append(call)

    computed_results: list[tuple[Call, HybridEvaluationResult]] = []
    failures: list[dict[str, str]] = []

    # Bounded concurrent evaluation of transcripts (CPU/LLM I/O isolated from DB session)
    worker_count = min(cfg.max_concurrency, max(1, len(to_compute)))
    with ThreadPoolExecutor(max_workers=worker_count) as pool:
        future_map = {
            pool.submit(
                eval_engine.evaluate_call,
                call_id=call.call_id,
                transcript_text=call.transcript_text,
                policies=policies,
            ): call
            for call in to_compute
        }
        for future in as_completed(future_map):
            call = future_map[future]
            try:
                res = future.result()
                computed_results.append((call, res))
            except Exception as exc:
                logger.exception("Batch evaluation failed for call %s", call.call_id)
                call.evaluation_status = "failed"
                failures.append({"call_id": call.call_id, "error": str(exc)})

    evaluated_count = 0
    for call, res in computed_results:
        try:
            saved = _persist_evaluation_result(
                db,
                call,
                res,
                existing=existing_evals.get(call.call_id),
                actor=actor,
            )
            evaluation_ids.append(saved.evaluation_id)
            evaluated_count += 1
        except Exception as exc:
            db.rollback()
            logger.exception("Persistence failed for call %s", call.call_id)
            failures.append({"call_id": call.call_id, "error": str(exc)})

    if failures:
        db.commit()

    duration_ms = round((time.perf_counter() - start) * 1000.0, 3)
    return BatchEvaluateResponse(
        requested_count=len(target_calls),
        evaluated_count=evaluated_count,
        skipped_duplicates=skipped_duplicates,
        failed_count=len(failures),
        evaluation_ids=evaluation_ids,
        failures=failures,
        duration_ms=duration_ms,
    )
