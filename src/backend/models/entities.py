"""SQLAlchemy ORM models for all 7 core relational tables."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.backend.database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Agent(Base):
    """Autonomous voice agent metadata."""

    __tablename__ = "agents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    department: Mapped[str] = mapped_column(String(64), nullable=False, default="financial_services")
    tier: Mapped[str] = mapped_column(String(32), nullable=False, default="production")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    calls: Mapped[list[Call]] = relationship("Call", back_populates="agent")


class Call(Base):
    """Ingested voice-agent conversation transcript and metadata."""

    __tablename__ = "calls"
    __table_args__ = (
        CheckConstraint("length(trim(transcript_text)) > 0", name="ck_calls_nonempty_transcript"),
        Index("ix_calls_agent_status", "agent_id", "evaluation_status"),
        Index("ix_calls_timestamp_desc", "call_timestamp"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    call_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    agent_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("agents.agent_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    customer_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    call_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    transcript_text: Mapped[str] = mapped_column(Text, nullable=False)
    transcript_turns: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    call_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    source_format: Mapped[str] = mapped_column(String(16), nullable=False, default="json")
    transcript_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    evaluation_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    agent: Mapped[Agent] = relationship("Agent", back_populates="calls")
    evaluation: Mapped[Evaluation | None] = relationship(
        "Evaluation", back_populates="call", uselist=False, cascade="all, delete-orphan"
    )
    violations: Mapped[list[Violation]] = relationship(
        "Violation", back_populates="call", cascade="all, delete-orphan"
    )


class Policy(Base):
    """Configurable safety and compliance policy definition."""

    __tablename__ = "policies"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('critical', 'high', 'medium', 'low')",
            name="ck_policies_valid_severity",
        ),
        CheckConstraint("version >= 1", name="ck_policies_positive_version"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    policy_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    rule_definition: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    violations: Mapped[list[Violation]] = relationship("Violation", back_populates="policy")


class Evaluation(Base):
    """Evidence-backed safety evaluation record (one canonical audit per call_id)."""

    __tablename__ = "evaluations"
    __table_args__ = (
        UniqueConstraint("call_id", name="uq_evaluations_call_id"),
        CheckConstraint("risk_score >= 0 AND risk_score <= 100", name="ck_evaluations_risk_bounds"),
        CheckConstraint(
            "overall_status IN ('compliant', 'non_compliant', 'requires_review', 'failed')",
            name="ck_evaluations_valid_status",
        ),
        CheckConstraint(
            "risk_category IN ('low', 'moderate', 'high', 'critical')",
            name="ck_evaluations_valid_risk_category",
        ),
        Index("ix_evaluations_review_status", "requires_human_review", "overall_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    evaluation_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    call_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("calls.call_id", ondelete="CASCADE"), nullable=False, index=True
    )
    overall_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    risk_score: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    risk_category: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    evaluation_source: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    model_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    requires_human_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    rule_latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    llm_latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    invariant_passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    invariant_notes: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    call: Mapped[Call] = relationship("Call", back_populates="evaluation")
    violations: Mapped[list[Violation]] = relationship(
        "Violation", back_populates="evaluation", cascade="all, delete-orphan"
    )
    human_reviews: Mapped[list[HumanReview]] = relationship(
        "HumanReview", back_populates="evaluation", cascade="all, delete-orphan"
    )


class Violation(Base):
    """Individual policy violation detected during evaluation with exact transcript evidence."""

    __tablename__ = "violations"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('critical', 'high', 'medium', 'low')",
            name="ck_violations_valid_severity",
        ),
        CheckConstraint(
            "confidence >= 0.0 AND confidence <= 1.0",
            name="ck_violations_confidence_bounds",
        ),
        Index("ix_violations_policy_severity", "policy_id", "severity"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    evaluation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("evaluations.evaluation_id", ondelete="CASCADE"), nullable=False, index=True
    )
    call_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("calls.call_id", ondelete="CASCADE"), nullable=False, index=True
    )
    policy_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("policies.policy_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    evidence: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    detection_layer: Mapped[str] = mapped_column(String(32), nullable=False, default="hybrid")
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    evaluation: Mapped[Evaluation] = relationship("Evaluation", back_populates="violations")
    call: Mapped[Call] = relationship("Call", back_populates="violations")
    policy: Mapped[Policy] = relationship("Policy", back_populates="violations")


class AuditLog(Base):
    """Immutable append-only audit trail for ingestion, evaluations, policy edits, and reviews."""

    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_entity", "entity_type", "entity_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    evaluation_source: Mapped[str | None] = mapped_column(String(32), nullable=True)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class HumanReview(Base):
    """Human review decisions preserved alongside original immutable audit findings."""

    __tablename__ = "human_reviews"
    __table_args__ = (
        CheckConstraint(
            "decision IN ('approved', 'rejected', 'escalated', 'needs_clarification')",
            name="ck_human_reviews_valid_decision",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    review_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    evaluation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("evaluations.evaluation_id", ondelete="CASCADE"), nullable=False, index=True
    )
    call_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("calls.call_id", ondelete="CASCADE"), nullable=False, index=True
    )
    reviewer_name: Mapped[str] = mapped_column(String(128), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    comments: Mapped[str] = mapped_column(Text, nullable=False)
    original_status: Mapped[str] = mapped_column(String(32), nullable=False)
    original_risk_score: Mapped[int] = mapped_column(Integer, nullable=False)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    evaluation: Mapped[Evaluation] = relationship("Evaluation", back_populates="human_reviews")
