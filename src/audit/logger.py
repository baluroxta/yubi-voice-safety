"""Append-only tamper-evident audit logging service."""

from datetime import datetime, timezone
import hashlib
import json
from typing import Any
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database.models import AuditLogRecord


def _canonical_json(data: dict[str, Any]) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), default=str)


def compute_entry_hash(
    prev_hash: str,
    event_id: str,
    timestamp_iso: str,
    event_type: str,
    actor: str,
    entity_type: str,
    entity_id: str,
    details_json: dict[str, Any],
) -> str:
    payload = "|".join(
        [
            prev_hash,
            event_id,
            timestamp_iso,
            event_type,
            actor,
            entity_type,
            entity_id,
            _canonical_json(details_json),
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class AuditLogger:
    """Writes immutable hash-chained audit records inside the caller's DB session."""

    @staticmethod
    def record(
        db: Session,
        *,
        event_type: str,
        actor: str,
        entity_type: str,
        entity_id: str,
        details: dict[str, Any] | None = None,
    ) -> AuditLogRecord:
        details_payload = details or {}
        last_entry = db.execute(
            select(AuditLogRecord).order_by(AuditLogRecord.id.desc()).limit(1)
        ).scalar_one_or_none()
        prev_hash = last_entry.entry_hash if last_entry is not None else "GENESIS"

        event_id = f"aud-{uuid.uuid4().hex[:16]}"
        now = datetime.now(timezone.utc)
        timestamp_iso = now.isoformat()
        entry_hash = compute_entry_hash(
            prev_hash=prev_hash,
            event_id=event_id,
            timestamp_iso=timestamp_iso,
            event_type=event_type,
            actor=actor,
            entity_type=entity_type,
            entity_id=entity_id,
            details_json=details_payload,
        )

        # Store ISO timestamp inside details as well so verification is timezone-format invariant
        stored_details = dict(details_payload)
        stored_details["_ts"] = timestamp_iso

        # Recompute with stored_details so verify_audit_chain uses identical deterministic input
        entry_hash = compute_entry_hash(
            prev_hash=prev_hash,
            event_id=event_id,
            timestamp_iso=timestamp_iso,
            event_type=event_type,
            actor=actor,
            entity_type=entity_type,
            entity_id=entity_id,
            details_json=stored_details,
        )

        record = AuditLogRecord(
            event_id=event_id,
            timestamp=now,
            event_type=event_type,
            actor=actor,
            entity_type=entity_type,
            entity_id=entity_id,
            details_json=stored_details,
            prev_hash=prev_hash,
            entry_hash=entry_hash,
        )
        db.add(record)
        return record


def verify_audit_chain(db: Session) -> dict[str, Any]:
    """Verifies that all audit entries form an unbroken SHA-256 hash chain."""
    rows = db.execute(select(AuditLogRecord).order_by(AuditLogRecord.id.asc())).scalars().all()
    expected_prev = "GENESIS"
    for idx, row in enumerate(rows):
        if row.prev_hash != expected_prev:
            return {
                "valid": False,
                "total_records": len(rows),
                "broken_at_id": row.id,
                "reason": f"prev_hash mismatch at index {idx}",
            }
        ts_iso = row.details_json.get("_ts") or row.timestamp.isoformat()
        recomputed = compute_entry_hash(
            prev_hash=row.prev_hash,
            event_id=row.event_id,
            timestamp_iso=ts_iso,
            event_type=row.event_type,
            actor=row.actor,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            details_json=row.details_json,
        )
        if recomputed != row.entry_hash:
            return {
                "valid": False,
                "total_records": len(rows),
                "broken_at_id": row.id,
                "reason": f"entry_hash tamper detected at id {row.id}",
            }
        expected_prev = row.entry_hash

    return {
        "valid": True,
        "total_records": len(rows),
        "head_hash": expected_prev,
    }
