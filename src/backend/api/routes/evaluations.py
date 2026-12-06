"""Evaluation execution & query REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from src.backend.core.exceptions import NotFoundError
from src.backend.database.session import get_db
from src.backend.models.entities import Evaluation
from src.backend.schemas.models import (
    BatchEvaluateRequest,
    BatchEvaluateResponse,
    EvaluationOut,
)
from src.backend.services.evaluation_service import evaluate_single_call, run_batch_evaluation

router = APIRouter(prefix="/api/evaluations", tags=["Evaluations"])


@router.post("/run/{call_id}", response_model=EvaluationOut)
def run_call_evaluation(
    call_id: str,
    force_reevaluate: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> EvaluationOut:
    """Run hybrid safety evaluation on a single ingested call (idempotent by default)."""
    evaluation, _skipped = evaluate_single_call(
        db, call_id, force_reevaluate=force_reevaluate
    )
    return evaluation  # type: ignore[return-value]


@router.post("/batch", response_model=BatchEvaluateResponse)
def batch_evaluate_calls(
    payload: BatchEvaluateRequest,
    db: Session = Depends(get_db),
) -> BatchEvaluateResponse:
    """Run bounded-concurrency batch evaluation across pending or specified calls."""
    return run_batch_evaluation(
        db,
        call_ids=payload.call_ids,
        only_pending=payload.only_pending,
        force_reevaluate=payload.force_reevaluate,
        batch_size=payload.batch_size,
    )


@router.get("", response_model=list[EvaluationOut])
def list_evaluations(
    status: str | None = Query(default=None),
    requires_review: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[EvaluationOut]:
    """List evaluations with optional status and human-review filtering."""
    stmt = (
        select(Evaluation)
        .options(selectinload(Evaluation.violations), selectinload(Evaluation.human_reviews))
        .order_by(desc(Evaluation.evaluated_at))
        .offset(offset)
        .limit(limit)
    )
    if status:
        stmt = stmt.where(Evaluation.overall_status == status.strip())
    if requires_review is not None:
        stmt = stmt.where(Evaluation.requires_human_review.is_(requires_review))
    return list(db.scalars(stmt).all())  # type: ignore[return-value]


@router.get("/{evaluation_id}", response_model=EvaluationOut)
def get_evaluation(evaluation_id: str, db: Session = Depends(get_db)) -> EvaluationOut:
    """Fetch a single evaluation with all violations and human reviews."""
    evaluation = db.scalar(
        select(Evaluation)
        .options(selectinload(Evaluation.violations), selectinload(Evaluation.human_reviews))
        .where(Evaluation.evaluation_id == evaluation_id)
    )
    if evaluation is None:
        raise NotFoundError(f"Evaluation '{evaluation_id}' not found.")
    return evaluation  # type: ignore[return-value]
