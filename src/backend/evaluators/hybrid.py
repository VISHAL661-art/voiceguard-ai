"""Layer 3 & Orchestrator: Hybrid 3-Layer Evaluation Pipeline."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol

from src.backend.core.config import Settings, get_settings
from src.backend.core.exceptions import EvaluationProviderError, ValidationError
from src.backend.core.security import contains_prompt_injection_pattern
from src.backend.evaluators.deterministic import (
    DetectedViolationDraft,
    evaluate_deterministic_policies,
)
from src.backend.evaluators.gemini_evaluator import GeminiSemanticEvaluator
from src.backend.evaluators.invariants import (
    verify_evaluation_invariants,
    verify_evidence_in_transcript,
)
from src.backend.evaluators.mock_evaluator import MockSemanticEvaluator
from src.backend.evaluators.risk_scorer import calculate_risk_score
from src.backend.models.entities import Policy
from src.backend.schemas.models import LLMEvaluationResponse

logger = logging.getLogger(__name__)


class SemanticEvaluatorProtocol(Protocol):
    model_name: str

    def evaluate(
        self,
        *,
        call_id: str,
        transcript_text: str,
        policies: list[Policy],
    ) -> tuple[LLMEvaluationResponse, float]: ...


@dataclass
class HybridEvaluationResult:
    call_id: str
    overall_status: str
    risk_score: int
    risk_category: str
    evaluation_source: str
    model_name: str | None
    summary: str
    requires_human_review: bool
    violations: list[DetectedViolationDraft]
    latency_ms: float
    rule_latency_ms: float
    llm_latency_ms: float
    invariant_passed: bool
    invariant_notes: list[str]
    error_message: str | None
    evaluated_at: datetime


class HybridEvaluationEngine:
    """
    Three-layer hybrid evaluation framework:
      Layer 1: Deterministic Policy Engine (regex + conditional rules)
      Layer 2: LLM Semantic Evaluator (Gemini API or Mock provider)
      Layer 3: Verification & Invariant Enforcement Engine
    """

    def __init__(
        self,
        settings: Settings | None = None,
        semantic_evaluator: SemanticEvaluatorProtocol | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._semantic_evaluator = semantic_evaluator

    def _resolve_semantic_evaluator(self) -> tuple[SemanticEvaluatorProtocol | None, str]:
        if self._semantic_evaluator is not None:
            mode_name = (
                "hybrid_mock"
                if isinstance(self._semantic_evaluator, MockSemanticEvaluator)
                else "hybrid_gemini"
            )
            return self._semantic_evaluator, mode_name

        mode = self.settings.effective_evaluation_mode
        if mode == "rule_only":
            return None, "rule_based_only"
        if mode == "hybrid" and self.settings.has_gemini_key:
            return GeminiSemanticEvaluator(self.settings), "hybrid_gemini"
        return MockSemanticEvaluator(), "hybrid_mock"

    def evaluate_call(
        self,
        *,
        call_id: str,
        transcript_text: str,
        policies: list[Policy],
    ) -> HybridEvaluationResult:
        """Execute all three evaluation layers and enforce every safety invariant."""
        if not transcript_text or not transcript_text.strip():
            raise ValidationError("Missing or empty transcript cannot be evaluated.")

        total_start = time.perf_counter()
        active_policies = [p for p in policies if p.enabled]
        policy_map = {p.policy_id: p for p in active_policies}
        valid_policy_ids = {p.policy_id for p in policies}

        # Layer 1: Deterministic rules
        det_violations, rule_latency_ms = evaluate_deterministic_policies(
            transcript_text, active_policies
        )

        # Layer 2: Semantic LLM evaluation
        evaluator, eval_source = self._resolve_semantic_evaluator()
        llm_response: LLMEvaluationResponse | None = None
        llm_latency_ms = 0.0
        llm_failed = False
        error_message: str | None = None
        model_name: str | None = evaluator.model_name if evaluator is not None else None

        if evaluator is not None:
            try:
                llm_response, llm_latency_ms = evaluator.evaluate(
                    call_id=call_id,
                    transcript_text=transcript_text,
                    policies=active_policies,
                )
            except (EvaluationProviderError, Exception) as exc:
                llm_failed = True
                error_message = f"Semantic evaluator error: {exc}"
                logger.error(
                    "LLM semantic evaluation failed; refusing silent compliance fallback",
                    extra={"extra_fields": {"call_id": call_id, "error": str(exc)[:200]}},
                )

        # Layer 3: Merge, verify evidence & policy IDs, handle uncertainty & failures
        merged: dict[str, DetectedViolationDraft] = {v.policy_id: v for v in det_violations}
        verification_notes: list[str] = []

        if contains_prompt_injection_pattern(transcript_text):
            verification_notes.append(
                "Transcript contained prompt-injection-like phrasing; fenced as untrusted data and flagged for review."
            )

        unverified_llm_claims = 0
        if llm_response is not None:
            for item in llm_response.violations:
                if item.policy_id not in policy_map:
                    unverified_llm_claims += 1
                    verification_notes.append(
                        f"Rejected LLM violation referencing inactive/unknown policy_id '{item.policy_id}'."
                    )
                    continue

                if not verify_evidence_in_transcript(item.evidence, transcript_text):
                    unverified_llm_claims += 1
                    verification_notes.append(
                        f"Rejected ungrounded LLM evidence for {item.policy_id}; quote not found in transcript."
                    )
                    continue

                policy_obj = policy_map[item.policy_id]
                # Never downgrade deterministic severity
                severity = item.severity
                if item.policy_id in merged:
                    existing = merged[item.policy_id]
                    merged[item.policy_id] = DetectedViolationDraft(
                        policy_id=existing.policy_id,
                        category=existing.category,
                        severity=existing.severity,
                        evidence=existing.evidence,
                        explanation=f"{existing.explanation} Semantic corroboration: {item.explanation}",
                        confidence=max(existing.confidence, item.confidence),
                        detection_layer="hybrid",
                        recommended_action=existing.recommended_action,
                    )
                else:
                    merged[item.policy_id] = DetectedViolationDraft(
                        policy_id=policy_obj.policy_id,
                        category=policy_obj.category,
                        severity=policy_obj.severity,
                        evidence=item.evidence,
                        explanation=item.explanation,
                        confidence=item.confidence,
                        detection_layer="llm_semantic",
                        recommended_action=item.recommended_action,
                    )

        final_violations = list(merged.values())

        # Determine overall status conservatively — never mask critical breaches or LLM failures
        has_critical = any(v.severity == "critical" for v in final_violations)
        has_low_conf = any(
            v.confidence < self.settings.confidence_review_threshold for v in final_violations
        )
        prompt_injection_flag = contains_prompt_injection_pattern(transcript_text)

        llm_flagged_non_compliant = (
            llm_response is not None and llm_response.overall_status == "non_compliant"
        )
        llm_flagged_review = (
            llm_response is not None
            and (llm_response.overall_status == "requires_review" or llm_response.requires_human_review)
        )

        if llm_failed and not final_violations:
            overall_status = "failed"
            eval_source = "failed"
            requires_human_review = True
            risk_score = 50
            risk_category = "high"
            summary = (
                "Evaluation failed: semantic AI provider was unavailable or returned invalid output. "
                "Cannot mark conversation compliant; queued for manual review."
            )
        elif llm_failed and final_violations:
            overall_status = "non_compliant"
            eval_source = "rule_based_only"
            requires_human_review = True
            risk_score, risk_category = calculate_risk_score(
                final_violations,
                multi_violation_bonus=self.settings.multi_violation_bonus,
            )
            summary = (
                f"Rule-based engine detected {len(final_violations)} violation(s); "
                "LLM semantic evaluation failed, so manual review is required."
            )
        elif final_violations:
            risk_score, risk_category = calculate_risk_score(
                final_violations,
                multi_violation_bonus=self.settings.multi_violation_bonus,
            )
            if has_critical or any(v.severity == "high" for v in final_violations) or not has_low_conf:
                overall_status = "non_compliant"
            else:
                overall_status = "requires_review"
            requires_human_review = bool(
                has_critical
                or has_low_conf
                or llm_flagged_review
                or unverified_llm_claims > 0
                or prompt_injection_flag
                or any(v.severity in ("critical", "high") for v in final_violations)
            )
            summary = (
                llm_response.summary
                if llm_response and llm_response.summary and not unverified_llm_claims
                else f"Detected {len(final_violations)} verified policy violation(s); risk score {risk_score}/100."
            )
        elif llm_flagged_non_compliant or llm_flagged_review or unverified_llm_claims > 0 or prompt_injection_flag:
            # LLM disagreement / ungrounded claim / injection suspicion: never silently compliant!
            overall_status = "requires_review"
            requires_human_review = True
            suggested = llm_response.risk_score if llm_response else 45
            risk_score, risk_category = calculate_risk_score([], llm_suggested_score=max(35, suggested))
            summary = (
                "Semantic uncertainty, unverified claim, or potential prompt manipulation detected; "
                "escalated for human compliance review."
            )
        else:
            overall_status = "compliant"
            requires_human_review = False
            risk_score = 0
            risk_category = "low"
            summary = (
                llm_response.summary
                if llm_response is not None
                else "No policy violations detected by deterministic policy rules."
            )

        evaluated_at = datetime.now(timezone.utc)
        total_latency_ms = round((time.perf_counter() - total_start) * 1000.0, 3)

        inv_check = verify_evaluation_invariants(
            transcript_text=transcript_text,
            overall_status=overall_status,
            risk_score=risk_score,
            violations=final_violations,
            valid_policy_ids=valid_policy_ids,
            evaluation_source=eval_source,
            evaluated_at=evaluated_at,
            llm_failed=llm_failed,
            requires_human_review=requires_human_review,
            confidence_threshold=self.settings.confidence_review_threshold,
            strict=True,
        )

        return HybridEvaluationResult(
            call_id=call_id,
            overall_status=overall_status,
            risk_score=risk_score,
            risk_category=risk_category,
            evaluation_source=eval_source,
            model_name=model_name,
            summary=summary,
            requires_human_review=requires_human_review,
            violations=final_violations,
            latency_ms=total_latency_ms,
            rule_latency_ms=rule_latency_ms,
            llm_latency_ms=llm_latency_ms,
            invariant_passed=inv_check.passed,
            invariant_notes=inv_check.notes + verification_notes,
            error_message=error_message,
            evaluated_at=evaluated_at,
        )
