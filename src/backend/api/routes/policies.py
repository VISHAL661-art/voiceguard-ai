"""Policy Management REST API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from src.backend.database.session import get_db
from src.backend.policies import service as policy_service
from src.backend.schemas.models import PolicyCreate, PolicyOut, PolicyUpdate

router = APIRouter(prefix="/api/policies", tags=["Policies"])


@router.get("", response_model=list[PolicyOut])
def get_policies(
    enabled_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[PolicyOut]:
    return policy_service.list_policies(db, enabled_only=enabled_only)  # type: ignore[return-value]


@router.post("", response_model=PolicyOut, status_code=201)
def create_policy(payload: PolicyCreate, db: Session = Depends(get_db)) -> PolicyOut:
    return policy_service.create_policy(db, payload)  # type: ignore[return-value]


@router.put("/{policy_id}", response_model=PolicyOut)
def update_policy(
    policy_id: str,
    payload: PolicyUpdate,
    db: Session = Depends(get_db),
) -> PolicyOut:
    return policy_service.update_policy(db, policy_id, payload)  # type: ignore[return-value]


@router.delete("/{policy_id}")
def delete_policy(policy_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    return policy_service.delete_policy(db, policy_id)
