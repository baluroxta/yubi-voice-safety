"""Human review service preserving original automated evaluations and audit trail."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from src.audit.logger import AuditLogger
from src.database.models import EvaluationRecord, ReviewDecisionRecord
from src.database.session import get_write_lock

DECISION_TO_STATUS = {
    "APPROVE_FINDING": "APPROVED_FINDING",
    "REJECT_FALSE_POSITIVE": "REJECTED_FALSE_POSITIVE",
    "ESCALATE": "ESCALATED",
}


class ReviewService:
    @staticmethod
    def list_queue(
        db: Session,
        *,
        review_status: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[EvaluationRecord]:
        stmt = (
            select(EvaluationRecord)
            .options(selectinload(EvaluationRecord.violations), selectinload(EvaluationRecord.reviews))
            .where(EvaluationRecord.compliance_status != "COMPLIANT")
        )
        if review_status:
            stmt = stmt.where(EvaluationRecord.review_status == review_status)
        stmt = stmt.order_by(EvaluationRecord.risk_score.desc(), EvaluationRecord.evaluated_at.desc())
        stmt = stmt.offset(offset).limit(limit)
        return list(db.execute(stmt).scalars().all())

    @staticmethod
    def submit_decision(
        db: Session,
        *,
        evaluation_id: str,
        reviewer_id: str,
        decision: str,
        rationale: str,
    ) -> EvaluationRecord:
        if decision not in DECISION_TO_STATUS:
            raise ValueError(
                f"Invalid decision '{decision}'. Must be one of {list(DECISION_TO_STATUS.keys())}."
            )
        if not reviewer_id.strip():
            raise ValueError("reviewer_id must be non-empty.")
        if not rationale.strip():
            raise ValueError("rationale must be non-empty.")

        new_status = DECISION_TO_STATUS[decision]

        with get_write_lock():
            stmt = (
                select(EvaluationRecord)
                .options(selectinload(EvaluationRecord.violations), selectinload(EvaluationRecord.reviews))
                .where(EvaluationRecord.id == evaluation_id)
            )
            evaluation = db.execute(stmt).scalar_one_or_none()
            if evaluation is None:
                raise LookupError(f"Evaluation '{evaluation_id}' not found.")

            prev_status = evaluation.review_status
            # Invariant #6: preserve original automated compliance_status, risk_score, and violations
            review_record = ReviewDecisionRecord(
                id=f"rev-{uuid.uuid4().hex[:16]}",
                evaluation_id=evaluation.id,
                reviewer_id=reviewer_id.strip(),
                decision=decision,
                rationale=rationale.strip(),
                previous_review_status=prev_status,
                new_review_status=new_status,
                preserved_compliance_status=evaluation.compliance_status,
                preserved_risk_score=evaluation.risk_score,
            )
            evaluation.review_status = new_status
            db.add(review_record)

            AuditLogger.record(
                db,
                event_type="REVIEW_SUBMITTED",
                actor=reviewer_id.strip(),
                entity_type="evaluation",
                entity_id=evaluation.id,
                details={
                    "decision": decision,
                    "previous_review_status": prev_status,
                    "new_review_status": new_status,
                    "preserved_compliance_status": evaluation.compliance_status,
                    "preserved_risk_score": evaluation.risk_score,
                    "rationale": rationale.strip(),
                },
            )
            db.commit()
            db.refresh(evaluation)
            return db.execute(stmt).scalar_one()
