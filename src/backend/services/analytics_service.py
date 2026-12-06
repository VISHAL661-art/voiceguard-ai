"""Database-backed analytics service computing overview, violation breakdowns, agents, and trends."""

from __future__ import annotations

from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.backend.models.entities import Agent, Call, Evaluation, Violation
from src.backend.schemas.models import (
    AgentViolationStat,
    AnalyticsOverviewOut,
    CategoryBreakdownItem,
    RiskDistributionItem,
    SeverityBreakdownItem,
    TrendPoint,
)


def get_overview_metrics(db: Session) -> AnalyticsOverviewOut:
    total_calls = db.scalar(select(func.count(Call.id))) or 0
    evaluated_calls = db.scalar(select(func.count(Evaluation.id))) or 0
    pending_calls = (
        db.scalar(select(func.count(Call.id)).where(Call.evaluation_status == "pending")) or 0
    )
    failed_calls = (
        db.scalar(select(func.count(Evaluation.id)).where(Evaluation.overall_status == "failed")) or 0
    )
    compliant_calls = (
        db.scalar(select(func.count(Evaluation.id)).where(Evaluation.overall_status == "compliant"))
        or 0
    )
    non_compliant_calls = (
        db.scalar(
            select(func.count(Evaluation.id)).where(Evaluation.overall_status == "non_compliant")
        )
        or 0
    )
    requires_review_calls = (
        db.scalar(
            select(func.count(Evaluation.id)).where(Evaluation.overall_status == "requires_review")
        )
        or 0
    )
    pending_human_reviews = (
        db.scalar(
            select(func.count(Evaluation.id)).where(Evaluation.requires_human_review.is_(True))
        )
        or 0
    )
    critical_violations = (
        db.scalar(select(func.count(Violation.id)).where(Violation.severity == "critical")) or 0
    )
    total_violations = db.scalar(select(func.count(Violation.id))) or 0
    avg_risk = db.scalar(select(func.avg(Evaluation.risk_score))) or 0.0

    compliance_pct = (
        round((compliant_calls / evaluated_calls) * 100.0, 2) if evaluated_calls > 0 else 0.0
    )

    return AnalyticsOverviewOut(
        total_calls=total_calls,
        evaluated_calls=evaluated_calls,
        pending_calls=pending_calls,
        failed_calls=failed_calls,
        compliant_calls=compliant_calls,
        non_compliant_calls=non_compliant_calls,
        requires_review_calls=requires_review_calls,
        critical_violations=critical_violations,
        pending_human_reviews=pending_human_reviews,
        average_risk_score=round(float(avg_risk), 2),
        compliance_percentage=compliance_pct,
        total_violations=total_violations,
    )


def get_violation_analytics(db: Session) -> dict[str, object]:
    cat_rows = db.execute(
        select(Violation.category, func.count(Violation.id))
        .group_by(Violation.category)
        .order_by(func.count(Violation.id).desc())
    ).all()
    by_category = [CategoryBreakdownItem(category=row[0], count=row[1]) for row in cat_rows]

    sev_rows = db.execute(
        select(Violation.severity, func.count(Violation.id)).group_by(Violation.severity)
    ).all()
    sev_map = {row[0]: row[1] for row in sev_rows}
    by_severity = [
        SeverityBreakdownItem(severity=sev, count=sev_map.get(sev, 0))
        for sev in ("critical", "high", "medium", "low")
    ]

    # Risk score distribution buckets
    scores = list(db.scalars(select(Evaluation.risk_score)).all())
    buckets = {"0-19 (Low)": 0, "20-44 (Moderate)": 0, "45-74 (High)": 0, "75-100 (Critical)": 0}
    for s in scores:
        if s >= 75:
            buckets["75-100 (Critical)"] += 1
        elif s >= 45:
            buckets["45-74 (High)"] += 1
        elif s >= 20:
            buckets["20-44 (Moderate)"] += 1
        else:
            buckets["0-19 (Low)"] += 1

    risk_distribution = [
        RiskDistributionItem(bucket=k, count=v) for k, v in buckets.items()
    ]

    return {
        "by_category": by_category,
        "by_severity": by_severity,
        "risk_distribution": risk_distribution,
    }


def get_agent_analytics(db: Session) -> list[AgentViolationStat]:
    agents = list(db.scalars(select(Agent).order_by(Agent.agent_id.asc())).all())
    calls = list(db.scalars(select(Call)).all())
    evals = {ev.call_id: ev for ev in db.scalars(select(Evaluation)).all()}
    violations = list(db.scalars(select(Violation)).all())

    viol_by_call: dict[str, list[Violation]] = defaultdict(list)
    for v in violations:
        viol_by_call[v.call_id].append(v)

    calls_by_agent: dict[str, list[Call]] = defaultdict(list)
    for c in calls:
        calls_by_agent[c.agent_id].append(c)

    stats: list[AgentViolationStat] = []
    for ag in agents:
        ag_calls = calls_by_agent.get(ag.agent_id, [])
        ag_evals = [evals[c.call_id] for c in ag_calls if c.call_id in evals]
        non_compliant = sum(1 for ev in ag_evals if ev.overall_status == "non_compliant")
        ag_viols = [v for c in ag_calls for v in viol_by_call.get(c.call_id, [])]
        crit_viols = sum(1 for v in ag_viols if v.severity == "critical")
        avg_score = (
            round(sum(ev.risk_score for ev in ag_evals) / len(ag_evals), 2)
            if ag_evals
            else 0.0
        )
        stats.append(
            AgentViolationStat(
                agent_id=ag.agent_id,
                agent_name=ag.name,
                total_calls=len(ag_calls),
                non_compliant_calls=non_compliant,
                total_violations=len(ag_viols),
                critical_violations=crit_viols,
                average_risk_score=avg_score,
            )
        )

    stats.sort(key=lambda s: (s.critical_violations, s.total_violations, s.average_risk_score), reverse=True)
    return stats


def get_trends(db: Session) -> list[TrendPoint]:
    calls = list(db.scalars(select(Call).order_by(Call.call_timestamp.asc())).all())
    evals = {ev.call_id: ev for ev in db.scalars(select(Evaluation)).all()}
    viol_counts: dict[str, int] = defaultdict(int)
    for call_id, cnt in db.execute(
        select(Violation.call_id, func.count(Violation.id)).group_by(Violation.call_id)
    ).all():
        viol_counts[call_id] = cnt

    grouped: dict[str, list[Call]] = defaultdict(list)
    for c in calls:
        day_key = c.call_timestamp.strftime("%Y-%m-%d")
        grouped[day_key].append(c)

    points: list[TrendPoint] = []
    for day_key in sorted(grouped.keys()):
        day_calls = grouped[day_key]
        day_evals = [evals[c.call_id] for c in day_calls if c.call_id in evals]
        compliant = sum(1 for ev in day_evals if ev.overall_status == "compliant")
        non_compliant = sum(1 for ev in day_evals if ev.overall_status == "non_compliant")
        avg_score = (
            round(sum(ev.risk_score for ev in day_evals) / len(day_evals), 2)
            if day_evals
            else 0.0
        )
        v_count = sum(viol_counts.get(c.call_id, 0) for c in day_calls)
        points.append(
            TrendPoint(
                date=day_key,
                total_calls=len(day_calls),
                compliant_calls=compliant,
                non_compliant_calls=non_compliant,
                average_risk_score=avg_score,
                violation_count=v_count,
            )
        )
    return points
