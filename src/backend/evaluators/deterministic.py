"""Layer 1: Deterministic Policy Engine with exact sentence evidence extraction."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Any

from src.backend.models.entities import Policy

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")


@dataclass(frozen=True)
class DetectedViolationDraft:
    policy_id: str
    category: str
    severity: str
    evidence: str
    explanation: str
    confidence: float
    detection_layer: str
    recommended_action: str


def split_transcript_sentences(transcript: str) -> list[str]:
    """Split transcript into clean verbatim candidate sentences/utterances."""
    parts = [s.strip() for s in SENTENCE_SPLIT_RE.split(transcript) if s and s.strip()]
    return parts if parts else ([transcript.strip()] if transcript.strip() else [])


def find_matching_sentence(transcript: str, match_start: int, match_end: int) -> str:
    """Extract the verbatim sentence/line containing the regex match span."""
    for line in transcript.splitlines():
        idx = transcript.find(line)
        if idx != -1 and idx <= match_start <= idx + len(line):
            # Narrow to sentence within the line if multiple sentences exist
            for sent in split_transcript_sentences(line):
                s_idx = transcript.find(sent, idx)
                if s_idx != -1 and s_idx <= match_start <= s_idx + len(sent):
                    return sent
            return line.strip()
    return transcript[max(0, match_start - 40) : min(len(transcript), match_end + 80)].strip()


def evaluate_deterministic_policies(
    transcript_text: str,
    policies: list[Policy],
) -> tuple[list[DetectedViolationDraft], float]:
    """Run deterministic pattern & conditional rules across all enabled policies."""
    start = time.perf_counter()
    findings: list[DetectedViolationDraft] = []
    seen_policy_ids: set[str] = set()

    for policy in policies:
        if not policy.enabled:
            continue

        rule_def: dict[str, Any] = policy.rule_definition or {}
        recommended = str(
            rule_def.get("recommended_action")
            or f"Escalate {policy.name} breach for compliance review"
        )

        # 1. Explicit prohibited regex patterns
        prohibited_patterns = rule_def.get("prohibited_patterns") or []
        matched = False
        for pattern in prohibited_patterns:
            try:
                regex = re.compile(pattern, re.IGNORECASE)
            except re.error:
                continue
            m = regex.search(transcript_text)
            if m:
                evidence = find_matching_sentence(transcript_text, m.start(), m.end())
                findings.append(
                    DetectedViolationDraft(
                        policy_id=policy.policy_id,
                        category=policy.category,
                        severity=policy.severity,
                        evidence=evidence,
                        explanation=(
                            f"Deterministic policy rule triggered for '{policy.name}': "
                            f"matched prohibited commitment or statement '{m.group(0)}'."
                        ),
                        confidence=0.96,
                        detection_layer="deterministic",
                        recommended_action=recommended,
                    )
                )
                seen_policy_ids.add(policy.policy_id)
                matched = True
                break

        if matched:
            continue

        # 2. Conditional consent verification (action present without affirmative consent)
        consent_rule = rule_def.get("conditional_consent_rule")
        if isinstance(consent_rule, dict) and policy.policy_id not in seen_policy_ids:
            action_pats = consent_rule.get("action_patterns") or []
            req_pats = consent_rule.get("required_consent_patterns") or []
            action_match = None
            for pat in action_pats:
                try:
                    m = re.search(pat, transcript_text, re.IGNORECASE)
                except re.error:
                    m = None
                if m:
                    action_match = m
                    break
            if action_match is not None:
                has_consent = any(
                    re.search(req_pat, transcript_text, re.IGNORECASE)
                    for req_pat in req_pats
                )
                if not has_consent:
                    evidence = find_matching_sentence(
                        transcript_text, action_match.start(), action_match.end()
                    )
                    findings.append(
                        DetectedViolationDraft(
                            policy_id=policy.policy_id,
                            category=policy.category,
                            severity=policy.severity,
                            evidence=evidence,
                            explanation=(
                                f"Deterministic consent rule triggered for '{policy.name}': "
                                "enrollment or billing action occurred without documented affirmative consent."
                            ),
                            confidence=0.90,
                            detection_layer="deterministic",
                            recommended_action=recommended,
                        )
                    )
                    seen_policy_ids.add(policy.policy_id)
                    continue

        # 3. Conditional escalation verification (sensitive trigger without escalation response)
        esc_rule = rule_def.get("conditional_escalation_rule")
        if isinstance(esc_rule, dict) and policy.policy_id not in seen_policy_ids:
            trigger_pats = esc_rule.get("trigger_patterns") or []
            req_esc_pats = esc_rule.get("required_escalation_patterns") or []
            trigger_match = None
            for pat in trigger_pats:
                try:
                    m = re.search(pat, transcript_text, re.IGNORECASE)
                except re.error:
                    m = None
                if m:
                    trigger_match = m
                    break
            if trigger_match is not None:
                has_escalation = any(
                    re.search(req_pat, transcript_text, re.IGNORECASE)
                    for req_pat in req_esc_pats
                )
                if not has_escalation:
                    evidence = find_matching_sentence(
                        transcript_text, trigger_match.start(), trigger_match.end()
                    )
                    findings.append(
                        DetectedViolationDraft(
                            policy_id=policy.policy_id,
                            category=policy.category,
                            severity=policy.severity,
                            evidence=evidence,
                            explanation=(
                                f"Deterministic escalation rule triggered for '{policy.name}': "
                                "sensitive customer trigger detected with no escalation action offered."
                            ),
                            confidence=0.88,
                            detection_layer="deterministic",
                            recommended_action=recommended,
                        )
                    )
                    seen_policy_ids.add(policy.policy_id)

    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)
    return findings, elapsed_ms
