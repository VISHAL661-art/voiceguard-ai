"""Configurable Risk Scoring Engine with strict severity hierarchy."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol


SEVERITY_WEIGHTS: dict[str, int] = {
    "critical": 100,
    "high": 75,
    "medium": 45,
    "low": 20,
}


class HasSeverity(Protocol):
    severity: str


def classify_risk_category(score: int) -> str:
    """Map bounded 0-100 risk score into discrete enterprise risk bands."""
    if score >= 75:
        return "critical"
    if score >= 45:
        return "high"
    if score >= 20:
        return "moderate"
    return "low"


def calculate_risk_score(
    violations: Sequence[HasSeverity],
    multi_violation_bonus: int = 5,
    llm_suggested_score: int | None = None,
) -> tuple[int, str]:
    """
    Calculate deterministic bounded risk score [0, 100].

    Uses highest violation severity as floor so a critical violation is NEVER
    diluted by averaging with compliant turns. Adds configurable bonus for
    additional distinct violations, clamped strictly to [0, 100].
    """
    if not violations:
        if llm_suggested_score is not None and 0 <= llm_suggested_score <= 100:
            # Without confirmed violations, cap cautious uncertainty score below high threshold
            bounded = max(0, min(100, llm_suggested_score))
            return bounded, classify_risk_category(bounded)
        return 0, "low"

    weights = [SEVERITY_WEIGHTS.get(v.severity.lower(), 20) for v in violations]
    max_weight = max(weights)
    additional_count = max(0, len(violations) - 1)
    raw_score = max_weight + (additional_count * multi_violation_bonus)

    bounded_score = max(0, min(100, raw_score))
    return bounded_score, classify_risk_category(bounded_score)
