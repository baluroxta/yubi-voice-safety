"""API request and response Pydantic schemas."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TurnIn(BaseModel):
    speaker: str
    text: str
    timestamp: str | None = None


class EvaluateRequest(BaseModel):
    call_id: str = Field(..., min_length=1, max_length=128)
    agent_id: str | None = None
    channel: str = "voice"
    call_timestamp: str | None = None
    idempotency_key: str | None = None
    turns: list[TurnIn] | None = None
    transcript: list[TurnIn] | str | None = None


class BatchEvaluateJsonRequest(BaseModel):
    transcripts: list[Any]


class ViolationOut(BaseModel):
    id: str
    policy_id: str
    policy_name: str
    category: str
    severity: str
    finding_type: str
    detection_source: str
    confidence: float
    turn_index: int
    speaker: str
    excerpt: str
    explanation: str
    matched_condition: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ReviewDecisionOut(BaseModel):
    id: str
    evaluation_id: str
    reviewer_id: str
    decision: str
    rationale: str
    previous_review_status: str
    new_review_status: str
    preserved_compliance_status: str
    preserved_risk_score: float
    created_at: datetime

    model_config = {"from_attributes": True}


class EvaluationOut(BaseModel):
    id: str
    call_id: str
    idempotency_key: str
    transcript_hash: str
    agent_id: str | None
    channel: str
    call_timestamp: datetime | None
    raw_transcript_json: list[dict[str, Any]]
    turn_count: int
    status: str
    error_message: str | None
    compliance_status: str
    risk_score: float
    highest_severity: str
    violation_count: int
    confirmed_violation_count: int
    potential_violation_count: int
    llm_status: str
    llm_notes: str | None
    latency_ms: float
    ruleset_version: str
    review_status: str
    batch_id: str | None
    evaluated_at: datetime
    idempotent_replay: bool = False
    violations: list[ViolationOut] = []
    reviews: list[ReviewDecisionOut] = []

    model_config = {"from_attributes": True}


class EvaluationListOut(BaseModel):
    total: int
    items: list[EvaluationOut]


class ReviewSubmitRequest(BaseModel):
    reviewer_id: str = Field(..., min_length=1, max_length=128)
    decision: str = Field(..., pattern=r"^(APPROVE_FINDING|REJECT_FALSE_POSITIVE|ESCALATE)$")
    rationale: str = Field(..., min_length=3, max_length=2000)


class AuditLogOut(BaseModel):
    id: int
    event_id: str
    timestamp: datetime
    event_type: str
    actor: str
    entity_type: str
    entity_id: str
    details_json: dict[str, Any]
    prev_hash: str
    entry_hash: str

    model_config = {"from_attributes": True}
