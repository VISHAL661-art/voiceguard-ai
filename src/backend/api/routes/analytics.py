"""Analytics, Human Review, and System Monitoring REST API routes."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from src.backend.core.config import get_settings
from src.backend.database.session import get_db
from src.backend.models.entities import Call, Evaluation, Policy
from src.backend.schemas.models import (
    AgentViolationStat,
    AnalyticsOverviewOut,
    EvaluationOut,
    HumanReviewCreate,
    HumanReviewOut,
    SystemStatusOut,
    TrendPoint,
)
from src.backend.services import analytics_service, review_service

APP_START_TIME = time.monotonic()

analytics_router = APIRouter(prefix="/api/analytics", tags=["Analytics"])
reviews_router = APIRouter(prefix="/api/reviews", tags=["Human Reviews"])
system_router = APIRouter(tags=["System"])


# ---------------------------------------------------------------------------
# Analytics Endpoints
# ---------------------------------------------------------------------------
@analytics_router.get("/overview", response_model=AnalyticsOverviewOut)
def analytics_overview(db: Session = Depends(get_db)) -> AnalyticsOverviewOut:
    return analytics_service.get_overview_metrics(db)


@analytics_router.get("/violations")
def analytics_violations(db: Session = Depends(get_db)) -> dict[str, object]:
    return analytics_service.get_violation_analytics(db)


@analytics_router.get("/agents", response_model=list[AgentViolationStat])
def analytics_agents(db: Session = Depends(get_db)) -> list[AgentViolationStat]:
    return analytics_service.get_agent_analytics(db)


@analytics_router.get("/trends", response_model=list[TrendPoint])
def analytics_trends(db: Session = Depends(get_db)) -> list[TrendPoint]:
    return analytics_service.get_trends(db)


# ---------------------------------------------------------------------------
# Human Review Endpoints
# ---------------------------------------------------------------------------
@reviews_router.get("/pending", response_model=list[EvaluationOut])
def pending_reviews(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[EvaluationOut]:
    return review_service.list_pending_reviews(db, limit=limit, offset=offset)  # type: ignore[return-value]


@reviews_router.get("/history", response_model=list[HumanReviewOut])
def review_history(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[HumanReviewOut]:
    return review_service.list_review_history(db, limit=limit, offset=offset)  # type: ignore[return-value]


@reviews_router.post("/{evaluation_id}", response_model=HumanReviewOut, status_code=201)
def submit_review(
    evaluation_id: str,
    payload: HumanReviewCreate,
    db: Session = Depends(get_db),
) -> HumanReviewOut:
    return review_service.submit_human_review(db, evaluation_id, payload)  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# System & Health Endpoints
# ---------------------------------------------------------------------------
@system_router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict[str, object]:
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "status": "healthy" if db_ok else "degraded",
        "database": "connected" if db_ok else "disconnected",
    }


@system_router.get("/api/system/status", response_model=SystemStatusOut)
def system_status(db: Session = Depends(get_db)) -> SystemStatusOut:
    settings = get_settings()
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    total_calls = db.scalar(select(func.count(Call.id))) or 0
    total_evals = db.scalar(select(func.count(Evaluation.id))) or 0
    pending_calls = (
        db.scalar(select(func.count(Call.id)).where(Call.evaluation_status == "pending")) or 0
    )
    failed_evals = (
        db.scalar(select(func.count(Evaluation.id)).where(Evaluation.overall_status == "failed")) or 0
    )
    avg_latency = db.scalar(select(func.avg(Evaluation.latency_ms))) or 0.0
    active_policies = (
        db.scalar(select(func.count(Policy.id)).where(Policy.enabled.is_(True))) or 0
    )

    return SystemStatusOut(
        status="healthy" if db_ok else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        database_connected=db_ok,
        evaluation_mode=settings.effective_evaluation_mode,
        gemini_configured=settings.has_gemini_key,
        gemini_model=settings.gemini_model,
        total_calls=total_calls,
        total_evaluations=total_evals,
        pending_calls=pending_calls,
        failed_evaluations=failed_evals,
        average_latency_ms=round(float(avg_latency), 2),
        active_policies=active_policies,
        batch_size=settings.batch_size,
        max_concurrency=settings.max_concurrency,
        uptime_seconds=round(time.monotonic() - APP_START_TIME, 2),
    )
