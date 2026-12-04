"""Policy repository with seeding, CRUD, and audit logging."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.audit.logger import AuditLogger
from src.database.models import PolicyRecord
from src.database.session import get_write_lock
from src.policies.default_policies import DEFAULT_POLICIES
from src.policies.models import PolicyCreate, PolicyUpdate


class PolicyRepository:
    @staticmethod
    def ensure_default_policies(db: Session) -> int:
        changed = 0
        with get_write_lock():
            existing_map = {
                p.id: p for p in db.execute(select(PolicyRecord)).scalars().all()
            }
            for spec in DEFAULT_POLICIES:
                existing = existing_map.get(spec["id"])
                if existing is None:
                    record = PolicyRecord(
                        id=spec["id"],
                        name=spec["name"],
                        category=spec["category"],
                        description=spec["description"],
                        severity=spec["severity"],
                        detection_conditions=spec["detection_conditions"],
                        enabled=spec["enabled"],
                        is_system=spec["is_system"],
                        version=1,
                    )
                    db.add(record)
                    changed += 1
                elif existing.is_system and existing.detection_conditions != spec["detection_conditions"]:
                    existing.name = spec["name"]
                    existing.description = spec["description"]
                    existing.severity = spec["severity"]
                    existing.detection_conditions = spec["detection_conditions"]
                    existing.version += 1
                    changed += 1
            if changed:
                db.commit()
        return changed

    @staticmethod
    def list_policies(
        db: Session,
        *,
        enabled_only: bool = False,
        category: str | None = None,
        severity: str | None = None,
    ) -> list[PolicyRecord]:
        stmt = select(PolicyRecord).order_by(PolicyRecord.id.asc())
        if enabled_only:
            stmt = stmt.where(PolicyRecord.enabled.is_(True))
        if category:
            stmt = stmt.where(PolicyRecord.category == category)
        if severity:
            stmt = stmt.where(PolicyRecord.severity == severity.upper())
        return list(db.execute(stmt).scalars().all())

    @staticmethod
    def get_policy(db: Session, policy_id: str) -> PolicyRecord | None:
        return db.get(PolicyRecord, policy_id)

    @staticmethod
    def create_policy(db: Session, payload: PolicyCreate, actor: str = "system_admin") -> PolicyRecord:
        policy_id = payload.id or f"POL-CUSTOM-{uuid.uuid4().hex[:6].upper()}"
        with get_write_lock():
            existing = db.get(PolicyRecord, policy_id)
            if existing is not None:
                raise ValueError(f"Policy '{policy_id}' already exists.")
            record = PolicyRecord(
                id=policy_id,
                name=payload.name,
                category=payload.category.value,
                description=payload.description,
                severity=payload.severity.value,
                detection_conditions=payload.detection_conditions,
                enabled=payload.enabled,
                is_system=False,
                version=1,
            )
            db.add(record)
            AuditLogger.record(
                db,
                event_type="POLICY_CREATED",
                actor=actor,
                entity_type="policy",
                entity_id=policy_id,
                details={
                    "name": record.name,
                    "category": record.category,
                    "severity": record.severity,
                    "enabled": record.enabled,
                },
            )
            db.commit()
            db.refresh(record)
            return record

    @staticmethod
    def update_policy(
        db: Session, policy_id: str, payload: PolicyUpdate, actor: str = "system_admin"
    ) -> PolicyRecord | None:
        with get_write_lock():
            record = db.get(PolicyRecord, policy_id)
            if record is None:
                return None
            changes: dict[str, object] = {}
            if payload.name is not None:
                record.name = payload.name
                changes["name"] = payload.name
            if payload.category is not None:
                record.category = payload.category.value
                changes["category"] = payload.category.value
            if payload.description is not None:
                record.description = payload.description
                changes["description"] = payload.description
            if payload.severity is not None:
                record.severity = payload.severity.value
                changes["severity"] = payload.severity.value
            if payload.detection_conditions is not None:
                record.detection_conditions = payload.detection_conditions
                changes["detection_conditions_updated"] = True
            if payload.enabled is not None:
                record.enabled = payload.enabled
                changes["enabled"] = payload.enabled

            if changes:
                record.version += 1
                AuditLogger.record(
                    db,
                    event_type="POLICY_UPDATED",
                    actor=actor,
                    entity_type="policy",
                    entity_id=policy_id,
                    details={"version": record.version, "changes": changes},
                )
                db.commit()
                db.refresh(record)
            return record
