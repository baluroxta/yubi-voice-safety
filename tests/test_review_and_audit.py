"""Tests for human review queue, decision persistence, and tamper detection in audit chain."""

import pytest
from sqlalchemy import select

from src.audit.logger import verify_audit_chain
from src.database.models import AuditLogRecord


@pytest.mark.asyncio
async def test_review_queue_workflow_and_audit_tamper_detection(client, test_env):
    _s, _e, session_factory = test_env

    # Create one compliant and one non-compliant evaluation
    await client.post(
        "/api/v1/evaluations",
        json={"call_id": "REV-COMP", "turns": [{"speaker": "agent", "text": "Subject to KYC."}]},
    )
    flagged = (
        await client.post(
            "/api/v1/evaluations",
            json={"call_id": "REV-FLAG", "turns": [{"speaker": "agent", "text": "Your loan is 100% guaranteed approval."}]},
        )
    ).json()

    queue = (await client.get("/api/v1/reviews/queue")).json()
    assert len(queue) == 1
    assert queue[0]["id"] == flagged["id"]

    dec = await client.post(
        f"/api/v1/reviews/{flagged['id']}/decisions",
        json={
            "reviewer_id": "lead-reviewer",
            "decision": "APPROVE_FINDING",
            "rationale": "Verified guaranteed loan approval claim.",
        },
    )
    assert dec.status_code == 200
    assert dec.json()["review_status"] == "APPROVED_FINDING"

    verify_ok = (await client.get("/api/v1/audit/verify")).json()
    assert verify_ok["valid"] is True

    # Simulate tampering with an audit log record directly in DB and confirm verifier catches it
    with session_factory() as db:
        first_log = db.execute(select(AuditLogRecord).order_by(AuditLogRecord.id.asc()).limit(1)).scalar_one()
        first_log.actor = "tampered_actor"
        db.commit()
        verify_bad = verify_audit_chain(db)
        assert verify_bad["valid"] is False
        assert verify_bad["broken_at_id"] == first_log.id
