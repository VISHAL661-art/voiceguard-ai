"""Automated tests explicitly verifying all 10 VoiceGuard AI system invariants."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from src.backend.core.config import Settings
from src.backend.core.exceptions import InvariantViolationError, ValidationError
from src.backend.evaluators.deterministic import DetectedViolationDraft
from src.backend.evaluators.hybrid import HybridEvaluationEngine
from src.backend.evaluators.invariants import verify_evaluation_invariants
from src.backend.models.entities import Policy
from src.backend.policies.catalog import DEFAULT_POLICIES
from src.backend.schemas.models import LLMEvaluationResponse, LLMViolationItem
from src.backend.services.evaluation_service import evaluate_single_call
from src.backend.services.ingestion import ingest_calls


def _policies() -> list[Policy]:
    return [
        Policy(
            policy_id=p["policy_id"],
            name=p["name"],
            description=p["description"],
            category=p["category"],
            severity=p["severity"],
            rule_definition=p["rule_definition"],
            enabled=True,
            version=1,
        )
        for p in DEFAULT_POLICIES
    ]


def test_invariant_1_critical_violation_never_compliant():
    v = DetectedViolationDraft(
        policy_id="POL_001",
        category="Financial Misrepresentation",
        severity="critical",
        evidence="Interest rate is 0% permanently.",
        explanation="False rate.",
        confidence=0.95,
        detection_layer="deterministic",
        recommended_action="Escalate",
    )
    with pytest.raises(InvariantViolationError, match="INV_01"):
        verify_evaluation_invariants(
            transcript_text="Agent: Interest rate is 0% permanently.",
            overall_status="compliant",
            risk_score=100,
            violations=[v],
            valid_policy_ids={"POL_001"},
            evaluation_source="hybrid_mock",
            evaluated_at=datetime.now(timezone.utc),
            llm_failed=False,
            requires_human_review=True,
            strict=True,
        )


def test_invariant_2_valid_policy_id_required():
    v = DetectedViolationDraft(
        policy_id="POL_NONEXISTENT",
        category="Unknown",
        severity="high",
        evidence="Some verbatim quote.",
        explanation="Unknown policy.",
        confidence=0.9,
        detection_layer="llm_semantic",
        recommended_action="Review",
    )
    with pytest.raises(InvariantViolationError, match="INV_02"):
        verify_evaluation_invariants(
            transcript_text="Agent: Some verbatim quote.",
            overall_status="non_compliant",
            risk_score=75,
            violations=[v],
            valid_policy_ids={"POL_001"},
            evaluation_source="hybrid_mock",
            evaluated_at=datetime.now(timezone.utc),
            llm_failed=False,
            requires_human_review=True,
            strict=True,
        )


def test_invariant_3_evidence_must_exist_in_transcript():
    v = DetectedViolationDraft(
        policy_id="POL_001",
        category="Financial Misrepresentation",
        severity="critical",
        evidence="Completely fabricated quote never spoken on the call",
        explanation="Hallucinated.",
        confidence=0.9,
        detection_layer="llm_semantic",
        recommended_action="Review",
    )
    with pytest.raises(InvariantViolationError, match="INV_03"):
        verify_evaluation_invariants(
            transcript_text="Agent: Hello, thank you for calling.",
            overall_status="non_compliant",
            risk_score=100,
            violations=[v],
            valid_policy_ids={"POL_001"},
            evaluation_source="hybrid_mock",
            evaluated_at=datetime.now(timezone.utc),
            llm_failed=False,
            requires_human_review=True,
            strict=True,
        )


def test_invariant_4_and_9_invalid_or_failed_llm_never_compliant():
    class _BrokenLLM:
        model_name = "broken-llm"

        def evaluate(self, **_kwargs):
            raise ValueError("Invalid JSON from LLM")

    engine = HybridEvaluationEngine(settings=Settings(), semantic_evaluator=_BrokenLLM())
    res = engine.evaluate_call(
        call_id="CALL_INV4",
        transcript_text="Customer: Hi.\nAgent: Hello, how can I help?",
        policies=_policies(),
    )
    assert res.overall_status == "failed"
    assert res.overall_status != "compliant"
    assert res.requires_human_review is True
    assert res.evaluation_source == "failed"


def test_invariant_5_duplicate_calls_never_create_duplicate_audits(db_session):
    ingest_calls(
        db_session,
        [
            {
                "call_id": "CALL_INV5",
                "agent_id": "AGT_001",
                "customer_id": "CUST_5",
                "timestamp": "2026-12-01T10:00:00Z",
                "transcript": "Agent: Your CVV is 901.",
            }
        ],
    )
    ev1, skipped1 = evaluate_single_call(db_session, "CALL_INV5")
    ev2, skipped2 = evaluate_single_call(db_session, "CALL_INV5")
    assert skipped1 is False
    assert skipped2 is True
    assert ev1.evaluation_id == ev2.evaluation_id


def test_invariant_6_missing_transcript_rejected():
    engine = HybridEvaluationEngine(settings=Settings(evaluation_mode="mock"))
    with pytest.raises(ValidationError):
        engine.evaluate_call(call_id="CALL_EMPTY", transcript_text="   ", policies=_policies())


def test_invariant_7_invalid_risk_score_rejected():
    with pytest.raises(InvariantViolationError, match="INV_07"):
        verify_evaluation_invariants(
            transcript_text="Agent: Hello.",
            overall_status="non_compliant",
            risk_score=140,
            violations=[],
            valid_policy_ids={"POL_001"},
            evaluation_source="hybrid_mock",
            evaluated_at=datetime.now(timezone.utc),
            llm_failed=False,
            requires_human_review=False,
            strict=True,
        )


def test_invariant_8_uncertain_evaluations_require_human_review():
    class _LowConfidenceLLM:
        model_name = "uncertain-llm"

        def evaluate(self, *, call_id: str, transcript_text: str, policies):
            return (
                LLMEvaluationResponse(
                    call_id=call_id,
                    overall_status="requires_review",
                    risk_score=40,
                    violations=[
                        LLMViolationItem(
                            policy_id="POL_005",
                            category="Misleading Statements",
                            severity="medium",
                            evidence="Probably no fees apply here.",
                            explanation="Uncertain wording.",
                            confidence=0.55,
                            recommended_action="Human check",
                        )
                    ],
                    summary="Uncertain compliance.",
                    requires_human_review=False,  # Intentionally false from LLM; Layer 3 must override!
                ),
                1.0,
            )

    engine = HybridEvaluationEngine(
        settings=Settings(confidence_review_threshold=0.75),
        semantic_evaluator=_LowConfidenceLLM(),
    )
    res = engine.evaluate_call(
        call_id="CALL_INV8",
        transcript_text="Agent: Probably no fees apply here.",
        policies=_policies(),
    )
    assert res.requires_human_review is True


def test_invariant_10_provenance_and_timestamp_retained():
    engine = HybridEvaluationEngine(settings=Settings(evaluation_mode="mock"))
    res = engine.evaluate_call(
        call_id="CALL_INV10",
        transcript_text="Agent: Standard APR depends on credit profile.",
        policies=_policies(),
    )
    assert res.evaluation_source == "hybrid_mock"
    assert res.evaluated_at is not None
