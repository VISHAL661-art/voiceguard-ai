"""Human review workflow service preserving immutable original audit findings."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from src.backend.core.exceptions import NotFoundError
from src.backend.models.entities import AuditLog, Evaluation, HumanReview
from src.backend.schemas.models import HumanReviewCreate


def list_pending_reviews(db: Session, limit: int = 100, offset: int = 0) -> list[Evaluation]:
    """Return flagged evaluations requiring human review."""
    stmt = (
        select(Evaluation)
        .options(selectinload(Evaluation.violations), selectinload(Evaluation.human_reviews))
        .where(Evaluation.requires_human_review.is_(True))
        .order_by(desc(Evaluation.risk_score), desc(Evaluation.evaluated_at))
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


def submit_human_review(
    db: Session,
    evaluation_id: str,
    payload: HumanReviewCreate,
) -> HumanReview:
    """
    Record a human review decision while preserving original AI audit findings.

    Original violations, original_status, and original_risk_score are NEVER erased.
    """
    evaluation = db.scalar(
        select(Evaluation)
        .options(selectinload(Evaluation.call))
        .where(Evaluation.evaluation_id == evaluation_id)
    )
    if evaluation is None:
        raise NotFoundError(f"Evaluation '{evaluation_id}' not found.")

    review = HumanReview(
        review_id=f"REV_{uuid.uuid4().hex[:12].upper()}",
        evaluation_id=evaluation.evaluation_id,
        call_id=evaluation.call_id,
        reviewer_name=payload.reviewer_name.strip(),
        decision=payload.decision,
        comments=payload.comments.strip(),
        original_status=evaluation.overall_status,
        original_risk_score=evaluation.risk_score,
        reviewed_at=datetime.now(timezone.utc),
    )
    db.add(review)

    # Clear pending flag only when reviewer reaches a terminal review decision
    if payload.decision in ("approved", "rejected"):
        evaluation.requires_human_review = False
        if evaluation.call is not None:
            evaluation.call.evaluation_status = "completed"
    else:
        evaluation.requires_human_review = True
        if evaluation.call is not None:
            evaluation.call.evaluation_status = "needs_review"

    db.add(
        AuditLog(
            event_id=f"EVT_{uuid.uuid4().hex[:12].upper()}",
            entity_type="review",
            entity_id=review.review_id,
            action=f"human_review_{payload.decision}",
            actor=payload.reviewer_name.strip(),
            evaluation_source=evaluation.evaluation_source,
            details={
                "evaluation_id": evaluation.evaluation_id,
                "call_id": evaluation.call_id,
                "decision": payload.decision,
                "preserved_original_status": evaluation.overall_status,
                "preserved_original_risk_score": evaluation.risk_score,
            },
        )
    )
    db.commit()
    db.refresh(review)
    return review


def list_review_history(db: Session, limit: int = 100, offset: int = 0) -> list[HumanReview]:
    """Return chronological audit history of all human reviews."""
    stmt = (
        select(HumanReview)
        .order_by(desc(HumanReview.reviewed_at))
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(stmt).all())
