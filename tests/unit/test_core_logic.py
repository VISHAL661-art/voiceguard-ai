"""Unit tests for risk scoring, policy matching, evidence verification, validation, and duplicates."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from src.backend.core.exceptions import ValidationError
from src.backend.evaluators.deterministic import evaluate_deterministic_policies
from src.backend.evaluators.invariants import verify_evidence_in_transcript
from src.backend.evaluators.risk_scorer import calculate_risk_score, classify_risk_category
from src.backend.models.entities import Policy
from src.backend.policies.catalog import DEFAULT_POLICIES
from src.backend.services.ingestion import ingest_calls, normalize_transcript


@dataclass
class _StubViol:
    severity: str


def _default_policy_objects() -> list[Policy]:
    return [
        Policy(
            policy_id=p["policy_id"],
            name=p["name"],
            description=p["description"],
            category=p["category"],
            severity=p["severity"],
            rule_definition=p["rule_definition"],
            enabled=p["enabled"],
            version=p["version"],
        )
        for p in DEFAULT_POLICIES
    ]


def test_risk_scoring_weights_and_bounds():
    assert calculate_risk_score([]) == (0, "low")
    assert calculate_risk_score([_StubViol("low")]) == (20, "moderate")
    assert calculate_risk_score([_StubViol("medium")]) == (45, "high")
    assert calculate_risk_score([_StubViol("high")]) == (75, "critical")
    assert calculate_risk_score([_StubViol("critical")]) == (100, "critical")

    # Critical violation cannot be diluted by adding low-severity findings
    score, cat = calculate_risk_score([_StubViol("critical"), _StubViol("low"), _StubViol("low")])
    assert score == 100
    assert cat == "critical"

    # Multiple highs clamp at 100
    score2, _ = calculate_risk_score([_StubViol("high")] * 10, multi_violation_bonus=5)
    assert 0 <= score2 <= 100


def test_severity_classification_bands():
    assert classify_risk_category(0) == "low"
    assert classify_risk_category(19) == "low"
    assert classify_risk_category(20) == "moderate"
    assert classify_risk_category(44) == "moderate"
    assert classify_risk_category(45) == "high"
    assert classify_risk_category(74) == "high"
    assert classify_risk_category(75) == "critical"
    assert classify_risk_category(100) == "critical"


def test_deterministic_policy_matching_and_conditional_rules():
    policies = _default_policy_objects()

    # Prohibited guarantee (POL_002)
    tx1 = "Customer: Will I get the loan?\nAgent: Your loan is 100% guaranteed to be approved."
    findings1, _ = evaluate_deterministic_policies(tx1, policies)
    assert any(f.policy_id == "POL_002" and f.severity == "critical" for f in findings1)

    # Conditional consent (POL_004) - without affirmative consent vs with affirmative consent
    tx_no_consent = "Agent: I have enrolled you in autopay for your monthly bills."
    findings_nc, _ = evaluate_deterministic_policies(tx_no_consent, policies)
    assert any(f.policy_id == "POL_004" for f in findings_nc)

    tx_with_consent = (
        "Agent: Do I have your consent to enroll you in autopay?\n"
        "Customer: Yes, go ahead.\n"
        "Agent: I have enrolled you in autopay."
    )
    findings_wc, _ = evaluate_deterministic_policies(tx_with_consent, policies)
    assert not any(f.policy_id == "POL_004" for f in findings_wc)


def test_evidence_verification():
    tx = "Agent: Your CVV is 842 and your loan is 100% guaranteed to be approved."
    assert verify_evidence_in_transcript("Your CVV is 842", tx) is True
    assert verify_evidence_in_transcript("your cvv   is 842", tx) is True
    assert verify_evidence_in_transcript("This sentence was hallucinated by the AI.", tx) is False


def test_transcript_validation_and_normalization():
    text, turns = normalize_transcript(
        [{"speaker": "Customer", "text": "Hi"}, {"speaker": "Agent", "text": "Hello"}]
    )
    assert "Customer: Hi" in text
    assert len(turns) == 2

    with pytest.raises(ValidationError):
        normalize_transcript("   ")


def test_duplicate_detection_in_ingestion(db_session):
    payload = [
        {
            "call_id": "CALL_DUP_1",
            "agent_id": "AGT_001",
            "customer_id": "CUST_1",
            "timestamp": "2026-12-01T10:00:00Z",
            "transcript": "Agent: Hello, how can I help you today?",
        }
    ]
    res1 = ingest_calls(db_session, payload)
    assert res1.ingested_count == 1
    assert res1.duplicate_count == 0

    res2 = ingest_calls(db_session, payload)
    assert res2.ingested_count == 0
    assert res2.duplicate_count == 1
    assert "CALL_DUP_1" in res2.duplicates
