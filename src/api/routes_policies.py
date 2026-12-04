"""Policy management API routes."""

import re

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from src.database.session import get_db
from src.policies.models import PolicyCreate, PolicyOut, PolicyUpdate
from src.policies.repository import PolicyRepository

router = APIRouter(prefix="/policies", tags=["Policies"])


def _validate_regex_patterns(conditions: dict) -> None:
    nested_quantifier_re = re.compile(r"\([^)]*[+*][^)]*\)[+*]")
    for key in ("patterns", "ambiguous_patterns", "customer_injection_patterns", "agent_compliance_patterns"):
        for pat in conditions.get(key, []) or []:
            if not isinstance(pat, str):
                raise HTTPException(status_code=422, detail=f"Pattern in '{key}' must be a string.")
            if len(pat) > 500 or nested_quantifier_re.search(pat):
                raise HTTPException(status_code=422, detail=f"Unsafe or oversized regex pattern in '{key}'.")
            try:
                re.compile(pat)
            except re.error as exc:
                raise HTTPException(status_code=422, detail=f"Invalid regex pattern '{pat}': {exc}") from exc


@router.get("", response_model=list[PolicyOut])
def list_policies(
    enabled_only: bool = Query(default=False),
    category: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[PolicyOut]:
    PolicyRepository.ensure_default_policies(db)
    records = PolicyRepository.list_policies(
        db, enabled_only=enabled_only, category=category, severity=severity
    )
    return [PolicyOut.model_validate(r) for r in records]


@router.post("", response_model=PolicyOut, status_code=status.HTTP_201_CREATED)
def create_policy(payload: PolicyCreate, db: Session = Depends(get_db)) -> PolicyOut:
    _validate_regex_patterns(payload.detection_conditions)
    try:
        record = PolicyRepository.create_policy(db, payload, actor="policy_admin")
        return PolicyOut.model_validate(record)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.patch("/{policy_id}", response_model=PolicyOut)
def update_policy(policy_id: str, payload: PolicyUpdate, db: Session = Depends(get_db)) -> PolicyOut:
    if payload.detection_conditions is not None:
        _validate_regex_patterns(payload.detection_conditions)
    record = PolicyRepository.update_policy(db, policy_id, payload, actor="policy_admin")
    if record is None:
        raise HTTPException(status_code=404, detail=f"Policy '{policy_id}' not found.")
    return PolicyOut.model_validate(record)
