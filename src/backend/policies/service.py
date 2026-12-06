"""Policy management CRUD and audit logging service."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.backend.core.exceptions import ConflictError, NotFoundError
from src.backend.models.entities import AuditLog, Policy
from src.backend.schemas.models import PolicyCreate, PolicyUpdate


def list_policies(db: Session, enabled_only: bool = False) -> list[Policy]:
    stmt = select(Policy).order_by(Policy.policy_id.asc())
    if enabled_only:
        stmt = stmt.where(Policy.enabled.is_(True))
    return list(db.scalars(stmt).all())


def get_policy(db: Session, policy_id: str) -> Policy:
    policy = db.scalar(select(Policy).where(Policy.policy_id == policy_id))
    if policy is None:
        raise NotFoundError(f"Policy '{policy_id}' not found.")
    return policy


def create_policy(db: Session, payload: PolicyCreate, actor: str = "admin") -> Policy:
    existing = db.scalar(select(Policy).where(Policy.policy_id == payload.policy_id))
    if existing is not None:
        raise ConflictError(f"Policy '{payload.policy_id}' already exists.")

    policy = Policy(
        policy_id=payload.policy_id,
        name=payload.name,
        description=payload.description,
        category=payload.category,
        severity=payload.severity,
        rule_definition=payload.rule_definition,
        enabled=payload.enabled,
        version=1,
    )
    db.add(policy)
    db.add(
        AuditLog(
            event_id=f"EVT_{uuid.uuid4().hex[:12].upper()}",
            entity_type="policy",
            entity_id=policy.policy_id,
            action="policy_created",
            actor=actor,
            details={"severity": policy.severity, "enabled": policy.enabled, "version": 1},
        )
    )
    db.commit()
    db.refresh(policy)
    return policy


def update_policy(db: Session, policy_id: str, payload: PolicyUpdate, actor: str = "admin") -> Policy:
    policy = get_policy(db, policy_id)
    changes: dict[str, object] = {}

    for field in ("name", "description", "category", "severity", "rule_definition", "enabled"):
        new_value = getattr(payload, field)
        if new_value is not None and getattr(policy, field) != new_value:
            changes[field] = {"from": getattr(policy, field), "to": new_value}
            setattr(policy, field, new_value)

    if changes:
        policy.version += 1
        db.add(
            AuditLog(
                event_id=f"EVT_{uuid.uuid4().hex[:12].upper()}",
                entity_type="policy",
                entity_id=policy.policy_id,
                action="policy_updated",
                actor=actor,
                details={"version": policy.version, "changes": changes},
            )
        )
        db.commit()
        db.refresh(policy)
    return policy


def delete_policy(db: Session, policy_id: str, actor: str = "admin") -> dict[str, str]:
    policy = get_policy(db, policy_id)
    # Soft-disable if referenced by historical violations to preserve audit referential integrity
    if policy.violations:
        policy.enabled = False
        policy.version += 1
        action = "policy_disabled_referenced"
        db.add(
            AuditLog(
                event_id=f"EVT_{uuid.uuid4().hex[:12].upper()}",
                entity_type="policy",
                entity_id=policy.policy_id,
                action=action,
                actor=actor,
                details={"reason": "Preserved historical violation references; policy disabled."},
            )
        )
        db.commit()
        return {"status": "disabled", "policy_id": policy_id}

    db.delete(policy)
    db.add(
        AuditLog(
            event_id=f"EVT_{uuid.uuid4().hex[:12].upper()}",
            entity_type="policy",
            entity_id=policy_id,
            action="policy_deleted",
            actor=actor,
            details={},
        )
    )
    db.commit()
    return {"status": "deleted", "policy_id": policy_id}
