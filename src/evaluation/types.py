"""Internal data types for the evaluation pipeline."""

from dataclasses import dataclass, field


@dataclass(slots=True)
class DetectedViolation:
    policy_id: str
    policy_name: str
    category: str
    severity: str
    finding_type: str  # CONFIRMED_VIOLATION | POTENTIAL_VIOLATION | NEEDS_HUMAN_REVIEW
    detection_source: str  # DETERMINISTIC | LLM_ASSISTED
    confidence: float
    turn_index: int
    speaker: str
    excerpt: str
    explanation: str
    matched_condition: str


@dataclass(slots=True)
class LLMCheckResult:
    status: str  # skipped_no_credentials | disabled | completed | timeout | error
    findings: list[DetectedViolation] = field(default_factory=list)
    notes: str | None = None


@dataclass(slots=True)
class EvaluationOutcome:
    compliance_status: str
    risk_score: float
    highest_severity: str
    violations: list[DetectedViolation]
    confirmed_count: int
    potential_count: int
    llm_status: str
    llm_notes: str | None
    review_status: str
    latency_ms: float
