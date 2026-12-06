"""Pydantic v2 request and response schemas for VoiceGuard AI."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


SeverityLevel = Literal["critical", "high", "medium", "low"]
OverallStatus = Literal["compliant", "non_compliant", "requires_review", "failed"]
RiskCategory = Literal["low", "moderate", "high", "critical"]
ReviewDecision = Literal["approved", "rejected", "escalated", "needs_clarification"]


# ---------------------------------------------------------------------------
# Call Ingestion Schemas
# ---------------------------------------------------------------------------
class TranscriptTurn(BaseModel):
    speaker: str = Field(..., min_length=1, max_length=64)
    text: str = Field(..., min_length=1)
    timestamp: str | None = None


class CallIngestItem(BaseModel):
    call_id: str = Field(..., min_length=1, max_length=64)
    agent_id: str = Field(..., min_length=1, max_length=64)
    customer_id: str = Field(default="CUST_SYNTH_000", min_length=1, max_length=64)
    timestamp: datetime | str
    transcript: str | list[TranscriptTurn]
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("call_id", "agent_id", "customer_id", mode="before")
    @classmethod
    def strip_ids(cls, v: Any) -> str:
        if v is None:
            return ""
        return str(v).strip()


class CallUploadJSONRequest(BaseModel):
    calls: list[CallIngestItem] = Field(..., min_length=1, max_length=2000)


class CallSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    call_id: str
    agent_id: str
    customer_id: str
    call_timestamp: datetime
    evaluation_status: str
    source_format: str
    risk_score: int | None = None
    risk_category: str | None = None
    overall_status: str | None = None
    violation_count: int = 0
    requires_human_review: bool = False
    created_at: datetime


class ViolationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int | None = None
    policy_id: str
    category: str
    severity: SeverityLevel
    evidence: str
    explanation: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    detection_layer: str = "hybrid"
    recommended_action: str


class HumanReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    review_id: str
    evaluation_id: str
    call_id: str
    reviewer_name: str
    decision: ReviewDecision
    comments: str
    original_status: str
    original_risk_score: int
    reviewed_at: datetime


class EvaluationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    evaluation_id: str
    call_id: str
    overall_status: OverallStatus
    risk_score: int = Field(..., ge=0, le=100)
    risk_category: RiskCategory
    evaluation_source: str
    model_name: str | None = None
    summary: str
    requires_human_review: bool
    latency_ms: float
    rule_latency_ms: float
    llm_latency_ms: float
    invariant_passed: bool
    invariant_notes: list[str] = Field(default_factory=list)
    error_message: str | None = None
    evaluated_at: datetime
    violations: list[ViolationOut] = Field(default_factory=list)
    human_reviews: list[HumanReviewOut] = Field(default_factory=list)


class CallDetailOut(BaseModel):
    call_id: str
    agent_id: str
    agent_name: str | None = None
    agent_department: str | None = None
    customer_id: str
    call_timestamp: datetime
    transcript_text: str
    transcript_turns: list[dict[str, Any]] = Field(default_factory=list)
    call_metadata: dict[str, Any] = Field(default_factory=dict)
    source_format: str
    evaluation_status: str
    created_at: datetime
    evaluation: EvaluationOut | None = None


class CallUploadResponse(BaseModel):
    ingested_count: int
    duplicate_count: int
    rejected_count: int
    ingested_call_ids: list[str]
    duplicates: list[str]
    errors: list[dict[str, str]]


class PaginatedCallsOut(BaseModel):
    items: list[CallSummaryOut]
    total: int
    page: int
    page_size: int
    total_pages: int


# ---------------------------------------------------------------------------
# Policy Schemas
# ---------------------------------------------------------------------------
class PolicyCreate(BaseModel):
    policy_id: str = Field(..., min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(..., min_length=2, max_length=128)
    description: str = Field(..., min_length=5)
    category: str = Field(..., min_length=2, max_length=64)
    severity: SeverityLevel
    rule_definition: dict[str, Any] = Field(default_factory=dict)
    enabled: bool = True


class PolicyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=128)
    description: str | None = Field(default=None, min_length=5)
    category: str | None = Field(default=None, min_length=2, max_length=64)
    severity: SeverityLevel | None = None
    rule_definition: dict[str, Any] | None = None
    enabled: bool | None = None


class PolicyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    policy_id: str
    name: str
    description: str
    category: str
    severity: SeverityLevel
    rule_definition: dict[str, Any]
    enabled: bool
    version: int
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Evaluation / LLM Output Schemas
# ---------------------------------------------------------------------------
class LLMViolationItem(BaseModel):
    policy_id: str = Field(..., min_length=1)
    category: str = Field(..., min_length=1)
    severity: SeverityLevel
    evidence: str = Field(..., min_length=1)
    explanation: str = Field(..., min_length=1)
    confidence: float = Field(..., ge=0.0, le=1.0)
    recommended_action: str = Field(..., min_length=1)


class LLMEvaluationResponse(BaseModel):
    """Strict structured JSON schema required from Gemini / Mock LLM evaluator."""

    call_id: str
    overall_status: Literal["compliant", "non_compliant", "requires_review"]
    risk_score: int = Field(..., ge=0, le=100)
    violations: list[LLMViolationItem] = Field(default_factory=list)
    summary: str = Field(..., min_length=1)
    requires_human_review: bool


class BatchEvaluateRequest(BaseModel):
    call_ids: list[str] | None = None
    only_pending: bool = True
    force_reevaluate: bool = False
    batch_size: int | None = Field(default=None, ge=1, le=500)


class BatchEvaluateResponse(BaseModel):
    requested_count: int
    evaluated_count: int
    skipped_duplicates: int
    failed_count: int
    evaluation_ids: list[str]
    failures: list[dict[str, str]]
    duration_ms: float


# ---------------------------------------------------------------------------
# Human Review Schemas
# ---------------------------------------------------------------------------
class HumanReviewCreate(BaseModel):
    reviewer_name: str = Field(..., min_length=2, max_length=128)
    decision: ReviewDecision
    comments: str = Field(..., min_length=3, max_length=2000)


# ---------------------------------------------------------------------------
# Analytics & System Schemas
# ---------------------------------------------------------------------------
class AnalyticsOverviewOut(BaseModel):
    total_calls: int
    evaluated_calls: int
    pending_calls: int
    failed_calls: int
    compliant_calls: int
    non_compliant_calls: int
    requires_review_calls: int
    critical_violations: int
    pending_human_reviews: int
    average_risk_score: float
    compliance_percentage: float
    total_violations: int


class CategoryBreakdownItem(BaseModel):
    category: str
    count: int


class SeverityBreakdownItem(BaseModel):
    severity: str
    count: int


class RiskDistributionItem(BaseModel):
    bucket: str
    count: int


class AgentViolationStat(BaseModel):
    agent_id: str
    agent_name: str
    total_calls: int
    non_compliant_calls: int
    total_violations: int
    critical_violations: int
    average_risk_score: float


class TrendPoint(BaseModel):
    date: str
    total_calls: int
    compliant_calls: int
    non_compliant_calls: int
    average_risk_score: float
    violation_count: int


class SystemStatusOut(BaseModel):
    status: str
    app_name: str
    version: str
    database_connected: bool
    evaluation_mode: str
    gemini_configured: bool
    gemini_model: str
    total_calls: int
    total_evaluations: int
    pending_calls: int
    failed_evaluations: int
    average_latency_ms: float
    active_policies: int
    batch_size: int
    max_concurrency: int
    uptime_seconds: float
