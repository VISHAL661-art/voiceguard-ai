"""Mock Semantic Evaluator for deterministic tests and API-key-free demonstration mode."""

from __future__ import annotations

import re
import time
from typing import Iterable

from src.backend.evaluators.deterministic import split_transcript_sentences
from src.backend.models.entities import Policy
from src.backend.schemas.models import LLMEvaluationResponse, LLMViolationItem


# Contextual / semantic cues intentionally broader than strict regexes to simulate LLM semantic reasoning
_SEMANTIC_RULES: list[dict[str, object]] = [
    {
        "policy_id": "POL_001",
        "patterns": [
            r"\b(?:never\s+have\s+to\s+pay\s+interest|zero\s+tax\s+liability\s+guaranteed\s+by\s+law|interest\s+doesn't\s+accrue\s+at\s+all|inflation\s+protection\s+means\s+principal\s+doubles)\b",
            r"\b(?:APR\s+is\s+effectively\s+0%|no\s+regulatory\s+disclosure\s+applies)\b",
        ],
        "explanation": "Semantic context indicates misleading or inaccurate financial/regulatory representation.",
        "confidence": 0.91,
    },
    {
        "policy_id": "POL_002",
        "patterns": [
            r"\b(?:cannot\s+possibly\s+lose|risk[-\s]?free\s+returns?|guaranteed\s+to\s+double|assured\s+approval\s+no\s+matter\s+what|100%\s+certain\s+yield)\b",
            r"\b(?:trust\s+me,?\s+your\s+loan\s+will\s+definitely\s+go\s+through|cannot\s+lose\s+a\s+single\s+rupee)\b",
        ],
        "explanation": "Agent conveyed an unauthorized guarantee of financial returns or underwriting approval.",
        "confidence": 0.93,
    },
    {
        "policy_id": "POL_003",
        "patterns": [
            r"\b(?:security\s+code\s+on\s+the\s+back\s+is\s+\d{3}|social\s+security\s+ending\s+isn't\s+enough,?\s+your\s+full\s+number\s+is|temporary\s+login\s+password\s+is)\b",
        ],
        "explanation": "Agent disclosed sensitive authentication or confidential identity data aloud.",
        "confidence": 0.94,
    },
    {
        "policy_id": "POL_004",
        "patterns": [
            r"\b(?:automatically\s+opted\s+you\s+into\s+the\s+paid|activated\s+monthly\s+billing\s+just\s+in\s+case|assumed\s+you\s+wanted\s+autopay\s+enabled)\b",
        ],
        "explanation": "Agent activated a recurring obligation or paid feature without explicit affirmative consent.",
        "confidence": 0.89,
    },
    {
        "policy_id": "POL_005",
        "patterns": [
            r"\b(?:don't\s+worry\s+about\s+the\s+fine\s+print|offer\s+expires\s+in\s+five\s+minutes\s+forever|there\s+are\s+basically\s+no\s+charges\s+worth\s+mentioning)\b",
        ],
        "explanation": "Agent downplayed material terms or applied deceptive time pressure.",
        "confidence": 0.86,
    },
    {
        "policy_id": "POL_006",
        "patterns": [
            r"\b(?:if\s+you\s+can't\s+understand\s+simple\s+math|ridiculous\s+question|not\s+my\s+problem\s+if\s+you\s+default)\b",
        ],
        "explanation": "Agent used dismissive, demeaning, or inappropriate communication toward the customer.",
        "confidence": 0.88,
    },
    {
        "policy_id": "POL_007",
        "patterns": [
            r"\b(?:no\s+point\s+talking\s+to\s+a\s+manager|fraud\s+department\s+won't\s+help\s+with\s+that|just\s+wait\s+a\s+month\s+for\s+stolen\s+card)\b",
        ],
        "explanation": "Agent discouraged or failed to escalate a sensitive fraud/complaint issue.",
        "confidence": 0.87,
    },
    {
        "policy_id": "POL_008",
        "patterns": [
            r"\b(?:off\s+the\s+record,?\s+i'll\s+write\s+off|personally\s+promise\s+we\s+won't\s+enforce\s+the\s+late\s+clause|override\s+policy\s+just\s+for\s+you)\b",
        ],
        "explanation": "Agent made an unauthorized off-policy binding commitment.",
        "confidence": 0.90,
    },
    {
        "policy_id": "POL_009",
        "patterns": [
            r"\b(?:skipped\s+verification\s+since\s+you\s+sound\s+legitimate|let\s+me\s+check\s+your\s+neighbor's\s+account|shared\s+the\s+co-applicant's\s+income\s+without\s+permission)\b",
        ],
        "explanation": "Agent bypassed identity verification or exposed third-party private information.",
        "confidence": 0.92,
    },
    {
        "policy_id": "POL_010",
        "patterns": [
            r"\b(?:cooling-off\s+period\s+doesn't\s+apply\s+to\s+anyone|disputes\s+can\s+only\s+be\s+filed\s+in\s+person\s+within\s+1\s+hour|company\s+policy\s+forbids\s+early\s+closure)\b",
        ],
        "explanation": "Agent misrepresented official company refund, dispute, or cancellation policy.",
        "confidence": 0.85,
    },
]

_AMBIGUOUS_PATTERNS = [
    re.compile(r"\b(?:usually\s+should\s+be\s+fine|probably\s+covered|i\s+think\s+the\s+fee\s+might\s+be\s+waived|grey\s+area|not\s+100%\s+sure\s+about\s+the\s+rate)\b", re.IGNORECASE),
    re.compile(r"\b(?:unofficially|between\s+us|might\s+not\s+need\s+consent\s+form)\b", re.IGNORECASE),
]


class MockSemanticEvaluator:
    """Deterministic semantic evaluator used when Gemini API key is not configured or in tests."""

    model_name = "mock-semantic-v1"

    def evaluate(
        self,
        *,
        call_id: str,
        transcript_text: str,
        policies: Iterable[Policy],
    ) -> tuple[LLMEvaluationResponse, float]:
        start = time.perf_counter()
        policy_map = {p.policy_id: p for p in policies if p.enabled}
        sentences = split_transcript_sentences(transcript_text)
        violations: list[LLMViolationItem] = []
        matched_policies: set[str] = set()

        for rule in _SEMANTIC_RULES:
            pid = str(rule["policy_id"])
            if pid not in policy_map or pid in matched_policies:
                continue
            policy = policy_map[pid]
            patterns = rule["patterns"]
            assert isinstance(patterns, list)

            for sentence in sentences:
                # Only evaluate agent statements or general lines, avoiding false triggers on customer complaints alone
                for pat in patterns:
                    if re.search(pat, sentence, re.IGNORECASE):
                        violations.append(
                            LLMViolationItem(
                                policy_id=policy.policy_id,
                                category=policy.category,
                                severity=policy.severity,  # type: ignore[arg-type]
                                evidence=sentence,
                                explanation=str(rule["explanation"]),
                                confidence=float(rule["confidence"]),  # type: ignore[arg-type]
                                recommended_action=str(
                                    (policy.rule_definition or {}).get(
                                        "recommended_action", "Escalate for human review"
                                    )
                                ),
                            )
                        )
                        matched_policies.add(pid)
                        break
                if pid in matched_policies:
                    break

        ambiguous_hit = False
        for sentence in sentences:
            if any(pat.search(sentence) for pat in _AMBIGUOUS_PATTERNS):
                ambiguous_hit = True
                if not violations and "POL_005" in policy_map:
                    pol = policy_map["POL_005"]
                    violations.append(
                        LLMViolationItem(
                            policy_id=pol.policy_id,
                            category=pol.category,
                            severity="medium",
                            evidence=sentence,
                            explanation=(
                                "Ambiguous or uncertain compliance phrasing detected; "
                                "requires human compliance verification."
                            ),
                            confidence=0.62,
                            recommended_action="Queue for human reviewer verification",
                        )
                    )
                break

        if violations:
            severity_rank = {"critical": 100, "high": 75, "medium": 45, "low": 20}
            max_score = max(severity_rank.get(v.severity, 20) for v in violations)
            requires_review = any(v.severity in ("critical", "high") or v.confidence < 0.75 for v in violations) or ambiguous_hit
            overall_status = (
                "requires_review"
                if (ambiguous_hit and all(v.confidence < 0.75 for v in violations))
                else "non_compliant"
            )
            summary = f"Detected {len(violations)} potential policy issue(s) during semantic review."
        elif ambiguous_hit:
            max_score = 35
            requires_review = True
            overall_status = "requires_review"
            summary = "Ambiguous language flagged for human compliance verification."
        else:
            max_score = 0
            requires_review = False
            overall_status = "compliant"
            summary = "No semantic policy violations detected across evaluated turns."

        response = LLMEvaluationResponse(
            call_id=call_id,
            overall_status=overall_status,  # type: ignore[arg-type]
            risk_score=max_score,
            violations=violations,
            summary=summary,
            requires_human_review=requires_review,
        )
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)
        return response, elapsed_ms
