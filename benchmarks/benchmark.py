"""Reproducible benchmarking module comparing Rule-Based, Semantic LLM, and Hybrid evaluation."""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Ensure project root is on sys.path when executed directly
ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.backend.core.config import Settings
from src.backend.evaluators.deterministic import evaluate_deterministic_policies
from src.backend.evaluators.gemini_evaluator import GeminiSemanticEvaluator
from src.backend.evaluators.hybrid import HybridEvaluationEngine
from src.backend.evaluators.mock_evaluator import MockSemanticEvaluator
from src.backend.models.entities import Policy
from src.backend.policies.catalog import DEFAULT_POLICIES


def _build_policy_models() -> list[Policy]:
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


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((pct / 100.0) * (len(sorted_vals) - 1)))))
    return round(sorted_vals[idx], 4)


def _classification_metrics(y_true: list[bool], y_pred: list[bool]) -> dict[str, float | int]:
    tp = sum(1 for t, p in zip(y_true, y_pred) if t and p)
    tn = sum(1 for t, p in zip(y_true, y_pred) if not t and not p)
    fp = sum(1 for t, p in zip(y_true, y_pred) if not t and p)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t and not p)
    total = len(y_true)

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    accuracy = (tp + tn) / total if total > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    fnr = fn / (fn + tp) if (fn + tp) > 0 else 0.0

    return {
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "accuracy": round(accuracy, 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1_score": round(f1, 4),
        "false_positive_rate": round(fpr, 4),
        "false_negative_rate": round(fnr, 4),
    }


def _latency_summary(latencies_ms: list[float], total_wall_s: float) -> dict[str, float]:
    ordered = sorted(latencies_ms)
    n = len(ordered)
    return {
        "avg_latency_ms": round(statistics.mean(ordered), 4) if n else 0.0,
        "median_latency_ms": round(statistics.median(ordered), 4) if n else 0.0,
        "p95_latency_ms": _percentile(ordered, 95.0),
        "p99_latency_ms": _percentile(ordered, 99.0),
        "throughput_calls_per_sec": round(n / total_wall_s, 2) if total_wall_s > 0 else 0.0,
        "total_wall_time_sec": round(total_wall_s, 4),
    }


def run_benchmark(limit: int | None = None, use_live_gemini: bool = False) -> dict[str, Any]:
    calls_path = ROOT_DIR / "datasets" / "sample_calls.json"
    gt_path = ROOT_DIR / "datasets" / "ground_truth.json"

    calls = json.loads(calls_path.read_text(encoding="utf-8"))["calls"]
    ground_truth = json.loads(gt_path.read_text(encoding="utf-8"))
    if limit:
        calls = calls[:limit]

    policies = _build_policy_models()
    y_true = [bool(ground_truth[c["call_id"]]["is_violation"]) for c in calls]

    # 1. Rule-based evaluation benchmark
    rule_preds: list[bool] = []
    rule_latencies: list[float] = []
    t0 = time.perf_counter()
    for c in calls:
        findings, elapsed_ms = evaluate_deterministic_policies(c["transcript"], policies)
        rule_preds.append(len(findings) > 0)
        rule_latencies.append(elapsed_ms)
    rule_wall = time.perf_counter() - t0

    # 2. LLM Semantic evaluator benchmark (Mock or Live Gemini)
    settings = Settings()
    if use_live_gemini and settings.has_gemini_key:
        llm_eval = GeminiSemanticEvaluator(settings)
        llm_provider_label = f"gemini:{settings.gemini_model}"
    else:
        llm_eval = MockSemanticEvaluator()
        llm_provider_label = "mock-semantic-v1"

    llm_preds: list[bool] = []
    llm_latencies: list[float] = []
    llm_failures = 0
    t1 = time.perf_counter()
    for c in calls:
        try:
            resp, elapsed_ms = llm_eval.evaluate(
                call_id=c["call_id"], transcript_text=c["transcript"], policies=policies
            )
            llm_preds.append(resp.overall_status != "compliant")
            llm_latencies.append(elapsed_ms)
        except Exception:
            llm_failures += 1
            llm_preds.append(True)
    llm_wall = time.perf_counter() - t1

    # 3. Combined Hybrid Evaluation benchmark
    hybrid_engine = HybridEvaluationEngine(settings=settings, semantic_evaluator=llm_eval)
    hybrid_preds: list[bool] = []
    hybrid_latencies: list[float] = []
    hybrid_local_latencies: list[float] = []
    hybrid_model_latencies: list[float] = []
    hybrid_failures = 0
    t2 = time.perf_counter()
    for c in calls:
        try:
            res = hybrid_engine.evaluate_call(
                call_id=c["call_id"], transcript_text=c["transcript"], policies=policies
            )
            hybrid_preds.append(res.overall_status != "compliant")
            hybrid_latencies.append(res.latency_ms)
            hybrid_model_latencies.append(res.llm_latency_ms)
            hybrid_local_latencies.append(round(max(0.0, res.latency_ms - res.llm_latency_ms), 4))
        except Exception:
            hybrid_failures += 1
            hybrid_preds.append(True)
    hybrid_wall = time.perf_counter() - t2

    report: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "source": "datasets/sample_calls.json",
            "total_conversations_processed": len(calls),
            "positive_violations": sum(y_true),
            "compliant_conversations": len(y_true) - sum(y_true),
        },
        "environment": {
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "processor": platform.processor(),
            "llm_provider": llm_provider_label,
            "assumptions": (
                "Measured single-process in-memory evaluation throughput on synthetic dataset. "
                "Model latency is separated from local rule/verification processing latency."
            ),
        },
        "rule_based_evaluation": {
            "api_failure_rate": 0.0,
            **_latency_summary(rule_latencies, rule_wall),
            "classification": _classification_metrics(y_true, rule_preds),
        },
        "llm_semantic_evaluation": {
            "provider": llm_provider_label,
            "api_failure_rate": round(llm_failures / len(calls), 4) if calls else 0.0,
            **_latency_summary(llm_latencies, llm_wall),
            "classification": _classification_metrics(y_true, llm_preds),
        },
        "hybrid_evaluation": {
            "api_failure_rate": round(hybrid_failures / len(calls), 4) if calls else 0.0,
            **_latency_summary(hybrid_latencies, hybrid_wall),
            "avg_local_processing_latency_ms": round(statistics.mean(hybrid_local_latencies), 4)
            if hybrid_local_latencies
            else 0.0,
            "avg_model_latency_ms": round(statistics.mean(hybrid_model_latencies), 4)
            if hybrid_model_latencies
            else 0.0,
            "classification": _classification_metrics(y_true, hybrid_preds),
        },
    }

    out_dir = ROOT_DIR / "benchmarks" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "latest_benchmark.json"
    out_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run VoiceGuard AI benchmark suite.")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of dataset calls")
    parser.add_argument(
        "--live-gemini",
        action="store_true",
        help="Use live Gemini API if GEMINI_API_KEY is configured",
    )
    args = parser.parse_args()
    report = run_benchmark(limit=args.limit, use_live_gemini=args.live_gemini)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
