"""Audit log query and chain verification routes."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.api.schemas import AuditLogOut
from src.audit.logger import verify_audit_chain
from src.database.models import AuditLogRecord
from src.database.session import get_db

router = APIRouter(prefix="/audit", tags=["Audit Logs"])


@router.get("/logs", response_model=list[AuditLogOut])
def list_audit_logs(
    event_type: str | None = Query(default=None),
    entity_id: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[AuditLogOut]:
    stmt = select(AuditLogRecord).order_by(AuditLogRecord.id.desc())
    if event_type:
        stmt = stmt.where(AuditLogRecord.event_type == event_type)
    if entity_id:
        stmt = stmt.where(AuditLogRecord.entity_id == entity_id)
    stmt = stmt.limit(limit)
    rows = list(db.execute(stmt).scalars().all())
    return [AuditLogOut.model_validate(r) for r in rows]


@router.get("/verify")
def verify_audit_integrity(db: Session = Depends(get_db)):
    return verify_audit_chain(db)
