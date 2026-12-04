"""Evaluation ingestion and query routes."""

from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from src.api.schemas import (
    BatchEvaluateJsonRequest,
    EvaluationListOut,
    EvaluationOut,
)
from src.database.models import EvaluationRecord
from src.database.session import get_db
from src.evaluation.pipeline import EvaluationPipeline
from src.ingestion.parser import parse_batch_csv, parse_batch_json, parse_raw_text_file
from src.ingestion.validator import TranscriptValidationError

router = APIRouter(prefix="/evaluations", tags=["Evaluations"])


def get_pipeline(request: Request) -> EvaluationPipeline:
    return request.app.state.pipeline


def _to_evaluation_out(record: EvaluationRecord, *, idempotent_replay: bool = False) -> EvaluationOut:
    out = EvaluationOut.model_validate(record)
    out.idempotent_replay = idempotent_replay
    return out


@router.post("", response_model=EvaluationOut, status_code=status.HTTP_200_OK)
async def evaluate_transcript(
    payload: dict,
    pipeline: EvaluationPipeline = Depends(get_pipeline),
) -> EvaluationOut:
    try:
        res = await pipeline.evaluate_single(payload, actor="api_user")
        return _to_evaluation_out(res.evaluation, idempotent_replay=res.idempotent_replay)
    except TranscriptValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/batch/json")
async def evaluate_batch_json(
    payload: BatchEvaluateJsonRequest | list[Any],
    pipeline: EvaluationPipeline = Depends(get_pipeline),
):
    items = payload.transcripts if isinstance(payload, BatchEvaluateJsonRequest) else payload
    if not items:
        raise HTTPException(status_code=422, detail="Batch transcripts list cannot be empty.")
    normalized_items = [item if isinstance(item, dict) else {"__invalid_item__": item} for item in items]
    try:
        return await pipeline.evaluate_batch(normalized_items, source_format="json", actor="api_user")
    except TranscriptValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/batch/upload")
async def evaluate_batch_file(
    file: UploadFile = File(...),
    pipeline: EvaluationPipeline = Depends(get_pipeline),
):
    content = await file.read()
    filename = file.filename or "upload"
    lower = filename.lower()
    try:
        if lower.endswith(".csv"):
            items = parse_batch_csv(content, filename=filename)
            fmt = "csv"
        elif lower.endswith(".tsv"):
            items = parse_batch_csv(content, filename=filename, delimiter="\t")
            fmt = "tsv"
        elif lower.endswith((".json", ".jsonl", ".ndjson")):
            items = parse_batch_json(content, filename=filename)
            fmt = "json"
        elif lower.endswith(".txt"):
            items = parse_raw_text_file(content, filename=filename)
            fmt = "txt"
        else:
            # Auto-detect JSON/JSONL vs CSV/TSV vs TXT
            stripped = content.lstrip()
            if stripped.startswith(b"[") or stripped.startswith(b"{"):
                items = parse_batch_json(content, filename=filename)
                fmt = "json"
            elif b"," in content[:512] or b"\t" in content[:512]:
                items = parse_batch_csv(content, filename=filename)
                fmt = "csv"
            else:
                items = parse_raw_text_file(content, filename=filename)
                fmt = "txt"
        return await pipeline.evaluate_batch(
            items, source_format=fmt, filename=filename, actor="api_upload"
        )
    except (ValueError, TranscriptValidationError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("", response_model=EvaluationListOut)
def list_evaluations(
    compliance_status: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    review_status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> EvaluationListOut:
    base_stmt = select(EvaluationRecord)
    count_stmt = select(func.count(EvaluationRecord.id))

    if compliance_status:
        base_stmt = base_stmt.where(EvaluationRecord.compliance_status == compliance_status)
        count_stmt = count_stmt.where(EvaluationRecord.compliance_status == compliance_status)
    if severity:
        base_stmt = base_stmt.where(EvaluationRecord.highest_severity == severity)
        count_stmt = count_stmt.where(EvaluationRecord.highest_severity == severity)
    if review_status:
        base_stmt = base_stmt.where(EvaluationRecord.review_status == review_status)
        count_stmt = count_stmt.where(EvaluationRecord.review_status == review_status)
    if search:
        pattern = f"%{search.strip()}%"
        cond = EvaluationRecord.call_id.ilike(pattern) | EvaluationRecord.id.ilike(pattern)
        base_stmt = base_stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = db.execute(count_stmt).scalar_one()
    stmt = (
        base_stmt.options(selectinload(EvaluationRecord.violations), selectinload(EvaluationRecord.reviews))
        .order_by(EvaluationRecord.evaluated_at.desc())
        .offset(offset)
        .limit(limit)
    )
    records = list(db.execute(stmt).scalars().all())
    return EvaluationListOut(
        total=total,
        items=[_to_evaluation_out(r) for r in records],
    )


@router.get("/{evaluation_id}", response_model=EvaluationOut)
def get_evaluation(evaluation_id: str, db: Session = Depends(get_db)) -> EvaluationOut:
    stmt = (
        select(EvaluationRecord)
        .options(selectinload(EvaluationRecord.violations), selectinload(EvaluationRecord.reviews))
        .where(EvaluationRecord.id == evaluation_id)
    )
    record = db.execute(stmt).scalar_one_or_none()
    if record is None:
        raise HTTPException(status_code=404, detail=f"Evaluation '{evaluation_id}' not found.")
    return _to_evaluation_out(record)
