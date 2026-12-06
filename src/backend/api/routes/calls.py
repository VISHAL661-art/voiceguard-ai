"""Calls & Transcript Ingestion REST API routes."""

from __future__ import annotations

import math
from typing import Literal

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session, selectinload

from src.backend.core.config import get_settings
from src.backend.core.exceptions import NotFoundError, ValidationError
from src.backend.database.session import get_db
from src.backend.models.entities import Call, Evaluation
from src.backend.schemas.models import (
    CallDetailOut,
    CallSummaryOut,
    CallUploadJSONRequest,
    CallUploadResponse,
    PaginatedCallsOut,
)
from src.backend.services.ingestion import ingest_calls, parse_csv_upload, parse_json_upload

router = APIRouter(prefix="/api/calls", tags=["Calls"])


@router.post("/upload", response_model=CallUploadResponse, status_code=201)
async def upload_calls(
    request: Request,
    file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
) -> CallUploadResponse:
    """
    Upload single or batch call transcripts via CSV/JSON multipart file OR raw JSON body.
    """
    settings = get_settings()

    if file is not None:
        filename = (file.filename or "").lower()
        content = await file.read()
        if len(content) > settings.max_upload_bytes:
            raise ValidationError(
                f"Uploaded file exceeds maximum allowed size of {settings.max_upload_size_mb} MB."
            )
        if not content.strip():
            raise ValidationError("Uploaded file is empty.")

        if filename.endswith(".csv") or (file.content_type and "csv" in file.content_type):
            rows = parse_csv_upload(content)
            return ingest_calls(db, rows, source_format="csv", actor="csv_upload")
        if filename.endswith(".json") or (file.content_type and "json" in file.content_type):
            rows = parse_json_upload(content)
            return ingest_calls(db, rows, source_format="json", actor="json_upload")
        raise ValidationError("Unsupported file type. Only .csv and .json files are allowed.")

    # Otherwise parse JSON request body
    body_bytes = await request.body()
    if len(body_bytes) > settings.max_upload_bytes:
        raise ValidationError(
            f"Request payload exceeds maximum allowed size of {settings.max_upload_size_mb} MB."
        )
    if not body_bytes.strip():
        raise ValidationError("Provide either a CSV/JSON file upload or a JSON request body.")

    raw_rows = parse_json_upload(body_bytes)
    # Validate items structure using CallUploadJSONRequest when wrapped or single list
    if len(raw_rows) > 2000:
        raise ValidationError("Single upload payload cannot exceed 2000 calls.")
    return ingest_calls(db, raw_rows, source_format="json", actor="json_api")


@router.get("", response_model=PaginatedCallsOut)
def list_calls(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    search: str | None = Query(default=None, max_length=128),
    agent_id: str | None = Query(default=None, max_length=64),
    status: str | None = Query(default=None, max_length=32),
    risk_category: str | None = Query(default=None, max_length=16),
    sort_by: Literal["call_timestamp", "created_at", "call_id", "risk_score"] = "call_timestamp",
    sort_order: Literal["asc", "desc"] = "desc",
    db: Session = Depends(get_db),
) -> PaginatedCallsOut:
    """List calls with search, filtering, sorting, and pagination."""
    stmt = select(Call).outerjoin(Evaluation, Evaluation.call_id == Call.call_id)

    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Call.call_id.ilike(term),
                Call.agent_id.ilike(term),
                Call.customer_id.ilike(term),
                Call.transcript_text.ilike(term),
            )
        )
    if agent_id:
        stmt = stmt.where(Call.agent_id == agent_id.strip())
    if status:
        s = status.strip()
        if s in ("compliant", "non_compliant", "requires_review", "failed"):
            stmt = stmt.where(
                or_(Call.evaluation_status == s, Evaluation.overall_status == s)
            )
        else:
            stmt = stmt.where(Call.evaluation_status == s)
    if risk_category:
        stmt = stmt.where(Evaluation.risk_category == risk_category.strip())

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = db.scalar(count_stmt) or 0

    sort_col = {
        "call_timestamp": Call.call_timestamp,
        "created_at": Call.created_at,
        "call_id": Call.call_id,
        "risk_score": Evaluation.risk_score,
    }[sort_by]
    order_fn = desc if sort_order == "desc" else asc

    paged_stmt = (
        stmt.options(selectinload(Call.evaluation).selectinload(Evaluation.violations))
        .order_by(order_fn(sort_col), desc(Call.id))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = list(db.scalars(paged_stmt).all())

    items = []
    for c in rows:
        ev = c.evaluation
        items.append(
            CallSummaryOut(
                call_id=c.call_id,
                agent_id=c.agent_id,
                customer_id=c.customer_id,
                call_timestamp=c.call_timestamp,
                evaluation_status=c.evaluation_status,
                source_format=c.source_format,
                risk_score=ev.risk_score if ev else None,
                risk_category=ev.risk_category if ev else None,
                overall_status=ev.overall_status if ev else None,
                violation_count=len(ev.violations) if ev else 0,
                requires_human_review=ev.requires_human_review if ev else False,
                created_at=c.created_at,
            )
        )

    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    return PaginatedCallsOut(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{call_id}", response_model=CallDetailOut)
def get_call_detail(call_id: str, db: Session = Depends(get_db)) -> CallDetailOut:
    """Return full call transcript, agent metadata, evaluation, violations, and reviews."""
    call = db.scalar(
        select(Call)
        .options(
            selectinload(Call.agent),
            selectinload(Call.evaluation).selectinload(Evaluation.violations),
            selectinload(Call.evaluation).selectinload(Evaluation.human_reviews),
        )
        .where(Call.call_id == call_id)
    )
    if call is None:
        raise NotFoundError(f"Call '{call_id}' not found.")

    return CallDetailOut(
        call_id=call.call_id,
        agent_id=call.agent_id,
        agent_name=call.agent.name if call.agent else None,
        agent_department=call.agent.department if call.agent else None,
        customer_id=call.customer_id,
        call_timestamp=call.call_timestamp,
        transcript_text=call.transcript_text,
        transcript_turns=call.transcript_turns or [],
        call_metadata=call.call_metadata or {},
        source_format=call.source_format,
        evaluation_status=call.evaluation_status,
        created_at=call.created_at,
        evaluation=call.evaluation,  # type: ignore[arg-type]
    )


@router.delete("/{call_id}")
def delete_call(call_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    """Delete a call record and its cascading evaluation/violation records."""
    call = db.scalar(select(Call).where(Call.call_id == call_id))
    if call is None:
        raise NotFoundError(f"Call '{call_id}' not found.")
    db.delete(call)
    db.commit()
    return {"status": "deleted", "call_id": call_id}
