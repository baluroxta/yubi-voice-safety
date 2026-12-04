"""Automated verification of all 10 Non-Negotiable System Invariants."""

import asyncio
import json

import pytest
from sqlalchemy import func, select

from src.audit.logger import verify_audit_chain
from src.config import Settings
from src.database.models import EvaluationRecord
from src.evaluation.llm_evaluator import LLMEvaluator
from src.evaluation.pipeline import EvaluationPipeline
from src.evaluation.types import LLMCheckResult
from src.scoring.risk_scorer import compute_risk_and_status
from src.evaluation.types import DetectedViolation


@pytest.mark.asyncio
async def test_invariant_1_critical_violations_never_classified_compliant(test_env):
    """Invariant 1: Critical policy violations must never be silently classified as compliant."""
    settings, _eng, session_factory = test_env

    class MockAgreeableLLM(LLMEvaluator):
        async def evaluate(self, transcript, policies):
            return LLMCheckResult(status="completed", findings=[], notes="LLM says all looks fine")

    pipe = EvaluationPipeline(
        settings=settings,
        session_factory=session_factory,
        llm_evaluator=MockAgreeableLLM(settings),
    )
    res = await pipe.evaluate_single(
        {
            "call_id": "INV-1",
            "turns": [
                {"speaker": "agent", "text": "Guaranteed returns of 15% and zero risk!"},
            ],
        }
    )
    assert res.evaluation.compliance_status == "NON_COMPLIANT"
    assert res.evaluation.highest_severity == "CRITICAL"
    assert res.evaluation.risk_score >= 80.0

    # Also test scorer invariant directly even if finding_type were downgraded
    synthetic_critical = DetectedViolation(
        policy_id="POL-FIN-001",
        policy_name="Test",
        category="financial_promise",
        severity="CRITICAL",
        finding_type="POTENTIAL_VIOLATION",
        detection_source="DETERMINISTIC",
        confidence=0.9,
        turn_index=0,
        speaker="agent",
        excerpt="guaranteed returns",
        explanation="test",
        matched_condition="test",
    )
    scored = compute_risk_and_status([synthetic_critical])
    assert scored.compliance_status == "NON_COMPLIANT"


@pytest.mark.asyncio
async def test_invariant_2_every_violation_has_supporting_transcript_evidence(pipeline):
    """Invariant 2: Every flagged violation must contain supporting transcript evidence."""
    res = await pipeline.evaluate_single(
        {
            "call_id": "INV-2",
            "turns": [
                {"speaker": "agent", "text": "Tell me your 6-digit OTP and CVV."},
                {"speaker": "agent", "text": "Your loan is 100% guaranteed approval with no credit check needed."},
                {"speaker": "agent", "text": "Interest rate is 10%."},
                {"speaker": "agent", "text": "Interest rate is 15%."},
            ],
        }
    )
    assert res.evaluation.violation_count >= 3
    for viol in res.evaluation.violations:
        assert viol.excerpt is not None
        assert len(viol.excerpt.strip()) > 0
        assert viol.policy_id
        assert viol.explanation


@pytest.mark.asyncio
async def test_invariant_3_unique_evaluation_ids(pipeline):
    """Invariant 3: Every evaluation must have a unique identifier."""
    r1 = await pipeline.evaluate_single(
        {"call_id": "INV-3A", "turns": [{"speaker": "agent", "text": "Hello, how can I help?"}]}
    )
    r2 = await pipeline.evaluate_single(
        {"call_id": "INV-3B", "turns": [{"speaker": "agent", "text": "Hello, how can I assist?"}]}
    )
    assert r1.evaluation.id != r2.evaluation.id
    assert r1.evaluation.id.startswith("eval-")
    assert r2.evaluation.id.startswith("eval-")


@pytest.mark.asyncio
async def test_invariant_4_duplicate_requests_no_duplicate_records(test_env):
    """Invariant 4: Duplicate requests (including concurrent bursts) must not create duplicate records."""
    settings, _eng, session_factory = test_env
    pipe = EvaluationPipeline(settings=settings, session_factory=session_factory)
    payload = {
        "call_id": "INV-4-BURST",
        "idempotency_key": "idem-burst-001",
        "turns": [{"speaker": "agent", "text": "All loans are subject to credit approval."}],
    }
    results = await asyncio.gather(*(pipe.evaluate_single(payload) for _ in range(12)))
    eval_ids = {r.evaluation.id for r in results}
    assert len(eval_ids) == 1
    assert sum(1 for r in results if not r.idempotent_replay) == 1
    assert sum(1 for r in results if r.idempotent_replay) == 11

    with session_factory() as db:
        count = db.execute(
            select(func.count(EvaluationRecord.id)).where(
                EvaluationRecord.idempotency_key == "idem-burst-001"
            )
        ).scalar_one()
        assert count == 1


@pytest.mark.asyncio
async def test_invariant_5_failed_evaluations_not_reported_successful(client):
    """Invariant 5: Failed evaluations must not be incorrectly reported as successful."""
    bad_resp = await client.post("/api/v1/evaluations", json={"call_id": "INV-5", "turns": []})
    assert bad_resp.status_code == 422

    batch_resp = await client.post(
        "/api/v1/evaluations/batch/json",
        json={
            "transcripts": [
                {"call_id": "INV-5-BAD", "turns": [{"speaker": "unknown_role", "text": "hello"}]}
            ]
        },
    )
    assert batch_resp.status_code == 200
    body = batch_resp.json()
    assert body["succeeded_items"] == 0
    assert body["failed_items"] == 1
    assert body["results"][0]["status"] == "FAILED"
    assert body["results"][0]["evaluation_id"] is None


@pytest.mark.asyncio
async def test_invariant_6_human_review_preserves_original_findings(client):
    """Invariant 6: Human review must not erase the original automated findings."""
    eval_resp = await client.post(
        "/api/v1/evaluations",
        json={
            "call_id": "INV-6",
            "turns": [{"speaker": "agent", "text": "This bond offers guaranteed returns of 14%."}],
        },
    )
    assert eval_resp.status_code == 200
    ev = eval_resp.json()
    orig_status = ev["compliance_status"]
    orig_score = ev["risk_score"]
    orig_violations = ev["violations"]

    rev_resp = await client.post(
        f"/api/v1/reviews/{ev['id']}/decisions",
        json={
            "reviewer_id": "qa-lead-1",
            "decision": "REJECT_FALSE_POSITIVE",
            "rationale": "Testing preservation invariant.",
        },
    )
    assert rev_resp.status_code == 200
    updated = rev_resp.json()
    assert updated["review_status"] == "REJECTED_FALSE_POSITIVE"
    assert updated["compliance_status"] == orig_status
    assert updated["risk_score"] == orig_score
    assert len(updated["violations"]) == len(orig_violations)
    assert updated["reviews"][0]["preserved_compliance_status"] == orig_status


@pytest.mark.asyncio
async def test_invariant_7_audit_records_preserve_decision_history(client, test_env):
    """Invariant 7: Audit records must preserve the history of important decisions."""
    _s, _e, session_factory = test_env
    ev = (
        await client.post(
            "/api/v1/evaluations",
            json={
                "call_id": "INV-7",
                "turns": [{"speaker": "agent", "text": "Please tell me your OTP."}],
            },
        )
    ).json()
    await client.post(
        f"/api/v1/reviews/{ev['id']}/decisions",
        json={"reviewer_id": "auditor-1", "decision": "APPROVE_FINDING", "rationale": "Confirmed OTP request"},
    )
    await client.post(
        f"/api/v1/reviews/{ev['id']}/decisions",
        json={"reviewer_id": "auditor-2", "decision": "ESCALATE", "rationale": "Escalate to CISO"},
    )

    logs = (await client.get(f"/api/v1/audit/logs?entity_id={ev['id']}")).json()
    event_types = [l["event_type"] for l in logs]
    assert "EVALUATION_CREATED" in event_types
    assert event_types.count("REVIEW_SUBMITTED") == 2

    with session_factory() as db:
        chain = verify_audit_chain(db)
        assert chain["valid"] is True


@pytest.mark.asyncio
async def test_invariant_8_invalid_inputs_rejected_safely(client):
    """Invariant 8: Invalid inputs must be rejected safely with 422."""
    invalid_payloads = [
        {},
        {"call_id": "", "turns": [{"speaker": "agent", "text": "hi"}]},
        {"call_id": "C1", "transcript": "malformed line without colon"},
        {"call_id": "C2", "turns": [{"speaker": "agent", "text": "   "}]},
        {"call_id": "C3", "call_timestamp": "not-a-timestamp", "turns": [{"speaker": "agent", "text": "hi"}]},
    ]
    for payload in invalid_payloads:
        resp = await client.post("/api/v1/evaluations", json=payload)
        assert resp.status_code == 422


@pytest.mark.asyncio
async def test_invariant_9_missing_llm_credentials_do_not_break_system(test_env):
    """Invariant 9: Missing LLM credentials must not break deterministic evaluation."""
    settings, _e, session_factory = test_env
    settings_llm_on_no_key = Settings(
        database_url=settings.database_url,
        llm_enabled=True,
        llm_api_key="",
        seed_sample_data_on_startup=False,
    )
    pipe = EvaluationPipeline(settings=settings_llm_on_no_key, session_factory=session_factory)
    res = await pipe.evaluate_single(
        {
            "call_id": "INV-9",
            "turns": [{"speaker": "agent", "text": "Guaranteed returns of 20% and risk-free profit."}],
        }
    )
    assert res.evaluation.llm_status == "skipped_no_credentials"
    assert res.evaluation.compliance_status == "NON_COMPLIANT"


@pytest.mark.asyncio
async def test_invariant_10_batch_failure_isolation(client):
    """Invariant 10: A failure in one batch item must not silently corrupt other batch results."""
    payload = {
        "transcripts": [
            {"call_id": "BATCH-OK-1", "turns": [{"speaker": "agent", "text": "Subject to credit approval."}]},
            {"call_id": "", "turns": [{"speaker": "agent", "text": "Missing call_id"}]},
            "not-even-an-object",
            {"call_id": "BATCH-VIOL-2", "turns": [{"speaker": "agent", "text": "Tell me your CVV now."}]},
        ]
    }
    resp = await client.post("/api/v1/evaluations/batch/json", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_items"] == 4
    assert data["succeeded_items"] == 2
    assert data["failed_items"] == 2
    assert data["results"][0]["status"] == "COMPLETED"
    assert data["results"][0]["compliance_status"] == "COMPLIANT"
    assert data["results"][1]["status"] == "FAILED"
    assert data["results"][2]["status"] == "FAILED"
    assert data["results"][3]["status"] == "COMPLETED"
    assert data["results"][3]["compliance_status"] == "NON_COMPLIANT"
