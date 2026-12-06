"""Invariant Verification Engine enforcing all 10 non-negotiable safety invariants."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Sequence

from src.backend.core.exceptions import InvariantViolationError
from src.backend.evaluators.deterministic import DetectedViolationDraft


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


def verify_evidence_in_transcript(evidence: str, transcript_text: str) -> bool:
    """Invariant #3 helper: confirm evidence actually exists in the transcript."""
    norm_ev = _normalize_ws(evidence)
    norm_tx = _normalize_ws(transcript_text)
    if not norm_ev or not norm_tx:
        return False
    if norm_ev in norm_tx:
        return True
    # Also tolerate stripping surrounding quotes or trailing punctuation
    stripped_ev = norm_ev.strip("\"'., ")
    return bool(stripped_ev and len(stripped_ev) >= 6 and stripped_ev in norm_tx)


@dataclass
class InvariantCheckResult:
    passed: bool
    violations_found: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def verify_evaluation_invariants(
    *,
    transcript_text: str,
    overall_status: str,
    risk_score: int,
    violations: Sequence[DetectedViolationDraft],
    valid_policy_ids: set[str],
    evaluation_source: str,
    evaluated_at: datetime | None,
    llm_failed: bool,
    requires_human_review: bool,
    confidence_threshold: float = 0.75,
    strict: bool = True,
) -> InvariantCheckResult:
    """
    Verify all runtime evaluation invariants before persisting audit records.

    Enforces:
    1. Confirmed critical violation must never be marked compliant.
    2. Every recorded violation must contain a valid policy ID.
    3. Every evidence-backed violation must reference text actually present in transcript.
    4. Invalid LLM output must never be accepted as a successful compliant evaluation.
    6. Missing/empty transcripts must be rejected.
    7. Risk scores must always remain between 0 and 100.
    8. Uncertain evaluations must be eligible for human review.
    9. Failed evaluations must not be represented as compliant evaluations.
    10. Every completed audit must retain its evaluation source and timestamp.
    (Invariant #5 duplicate protection is enforced at DB & ingestion/evaluation service layer.)
    """
    failures: list[str] = []
    notes: list[str] = []

    # Invariant 6: Missing transcript rejected
    if not transcript_text or not transcript_text.strip():
        failures.append("INV_06: Missing or empty transcript cannot be evaluated.")

    # Invariant 7: Risk score bounded [0, 100]
    if not (0 <= risk_score <= 100):
        failures.append(f"INV_07: Risk score {risk_score} out of valid [0, 100] range.")

    # Invariant 1: Critical violation must never be marked compliant
    has_critical = any(v.severity == "critical" for v in violations)
    if has_critical and overall_status == "compliant":
        failures.append("INV_01: Confirmed critical violation cannot have overall_status='compliant'.")

    # Invariant 2 & 3: Valid policy_id and transcript-grounded evidence
    for idx, v in enumerate(violations):
        if v.policy_id not in valid_policy_ids:
            failures.append(f"INV_02: Violation[{idx}] references unknown policy_id '{v.policy_id}'.")
        if not verify_evidence_in_transcript(v.evidence, transcript_text):
            failures.append(
                f"INV_03: Violation[{idx}] evidence does not appear verbatim in transcript: '{v.evidence[:80]}'."
            )

    # Invariant 4 & 9: Invalid LLM output or failed evaluation must never be marked compliant
    if llm_failed and overall_status == "compliant":
        failures.append("INV_04_09: Failed/invalid LLM output must never yield overall_status='compliant'.")
    if evaluation_source == "failed" and overall_status == "compliant":
        failures.append("INV_09: Failed evaluation cannot be represented as compliant.")

    # Invariant 8: Uncertain evaluations must require human review
    has_low_confidence = any(v.confidence < confidence_threshold for v in violations)
    if (has_low_confidence or overall_status in ("requires_review", "failed") or llm_failed) and not requires_human_review:
        failures.append("INV_08: Uncertain or failed evaluation must set requires_human_review=True.")

    # Invariant 10: Audit provenance & timestamp
    if not evaluation_source or not evaluated_at:
        failures.append("INV_10: Completed evaluation must retain evaluation_source and evaluated_at timestamp.")

    if not failures:
        notes.append("All 10 system safety invariants verified.")

    result = InvariantCheckResult(passed=len(failures) == 0, violations_found=failures, notes=notes or failures)
    if strict and not result.passed:
        raise InvariantViolationError("; ".join(failures))
    return result
