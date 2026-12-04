"""Risk scoring and compliance classification logic."""

from dataclasses import dataclass

from src.evaluation.types import DetectedViolation

SEVERITY_RANK = {
    "NONE": 0,
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
    "CRITICAL": 4,
}

SEVERITY_WEIGHTS = {
    "LOW": 15.0,
    "MEDIUM": 30.0,
    "HIGH": 55.0,
    "CRITICAL": 85.0,
}

FINDING_TYPE_MULTIPLIER = {
    "CONFIRMED_VIOLATION": 1.0,
    "POTENTIAL_VIOLATION": 0.65,
    "NEEDS_HUMAN_REVIEW": 0.55,
}


@dataclass(slots=True)
class RiskScoringResult:
    compliance_status: str
    risk_score: float
    highest_severity: str
    confirmed_count: int
    potential_count: int
    review_status: str


def compute_risk_and_status(violations: list[DetectedViolation]) -> RiskScoringResult:
    if not violations:
        return RiskScoringResult(
            compliance_status="COMPLIANT",
            risk_score=0.0,
            highest_severity="NONE",
            confirmed_count=0,
            potential_count=0,
            review_status="NOT_REQUIRED",
        )

    confirmed = [v for v in violations if v.finding_type == "CONFIRMED_VIOLATION"]
    potential_or_review = [
        v for v in violations if v.finding_type in {"POTENTIAL_VIOLATION", "NEEDS_HUMAN_REVIEW"}
    ]

    highest_sev = max(
        (v.severity for v in violations),
        key=lambda sev: SEVERITY_RANK.get(sev, 0),
    )

    # Calculate weighted score with diminishing marginal accumulation capped at 100.0
    weighted_terms = sorted(
        (
            SEVERITY_WEIGHTS.get(v.severity, 20.0)
            * FINDING_TYPE_MULTIPLIER.get(v.finding_type, 0.75)
            * max(0.5, min(1.0, v.confidence))
            for v in violations
        ),
        reverse=True,
    )
    score = 0.0
    for idx, val in enumerate(weighted_terms):
        score += val * (0.5 ** idx)
    score = round(min(100.0, max(5.0, score)), 2)

    # Enforce Invariant #1: critical violations are NEVER classified as compliant
    has_critical = any(v.severity == "CRITICAL" for v in violations)
    has_confirmed = len(confirmed) > 0
    has_human_review = any(v.finding_type == "NEEDS_HUMAN_REVIEW" for v in violations)

    if has_critical or has_confirmed:
        compliance_status = "NON_COMPLIANT"
    elif has_human_review:
        compliance_status = "NEEDS_HUMAN_REVIEW"
    else:
        compliance_status = "POTENTIAL_VIOLATION"

    return RiskScoringResult(
        compliance_status=compliance_status,
        risk_score=score,
        highest_severity=highest_sev,
        confirmed_count=len(confirmed),
        potential_count=len(potential_or_review),
        review_status="PENDING_REVIEW",
    )
