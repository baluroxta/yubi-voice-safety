"""Human review queue and decision submission routes."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from src.api.schemas import EvaluationOut, ReviewSubmitRequest
from src.database.session import get_db
from src.review.service import ReviewService

router = APIRouter(prefix="/reviews", tags=["Human Review"])


@router.get("/queue", response_model=list[EvaluationOut])
def get_review_queue(
    review_status: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[EvaluationOut]:
    records = ReviewService.list_queue(db, review_status=review_status, limit=limit, offset=offset)
    return [EvaluationOut.model_validate(r) for r in records]


@router.post("/{evaluation_id}/decisions", response_model=EvaluationOut)
def submit_review_decision(
    evaluation_id: str,
    payload: ReviewSubmitRequest,
    db: Session = Depends(get_db),
) -> EvaluationOut:
    try:
        updated = ReviewService.submit_decision(
            db,
            evaluation_id=evaluation_id,
            reviewer_id=payload.reviewer_id,
            decision=payload.decision,
            rationale=payload.rationale,
        )
        return EvaluationOut.model_validate(updated)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
