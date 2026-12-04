"""Orchestration pipeline for single and batch transcript safety evaluations."""

import asyncio
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
import time
from typing import Any
import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from src.audit.logger import AuditLogger
from src.config import Settings, get_settings
from src.database.models import BatchJobRecord, EvaluationRecord, PolicyRecord, ViolationRecord
from src.database.session import SessionLocal, get_write_lock
from src.evaluation.deterministic import DeterministicPolicyEngine
from src.evaluation.llm_evaluator import LLMEvaluator
from src.evaluation.types import DetectedViolation
from src.ingestion.service import compute_idempotency_key, compute_transcript_hash
from src.ingestion.validator import (
    NormalizedTranscript,
    TranscriptValidationError,
    validate_and_normalize_transcript,
)
from src.policies.repository import PolicyRepository
from src.scoring.risk_scorer import compute_risk_and_status


@dataclass(slots=True)
class PipelineSingleResult:
    evaluation: EvaluationRecord
    idempotent_replay: bool


@dataclass(slots=True)
class BatchItemResult:
    index: int
    call_id: str | None
    status: str  # COMPLETED | REPLAYED | FAILED
    evaluation_id: str | None = None
    compliance_status: str | None = None
    risk_score: float | None = None
    error: str | None = None


class EvaluationPipeline:
    """Thread-safe, idempotent, bounded-concurrency evaluation orchestrator."""

    def __init__(
        self,
        settings: Settings | None = None,
        session_factory: Callable[[], Session] | None = None,
        llm_evaluator: LLMEvaluator | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.session_factory = session_factory or SessionLocal
        self.deterministic_engine = DeterministicPolicyEngine()
        self.llm_evaluator = llm_evaluator or LLMEvaluator(self.settings)
        self._semaphore = asyncio.Semaphore(max(1, self.settings.max_concurrent_evaluations))
        self._inflight_locks_guard = asyncio.Lock()
        self._inflight_locks: dict[str, tuple[asyncio.Lock, int]] = {}

    @asynccontextmanager
    async def _acquire_key_lock(self, key: str):
        async with self._inflight_locks_guard:
            lock, count = self._inflight_locks.get(key, (asyncio.Lock(), 0))
            self._inflight_locks[key] = (lock, count + 1)
        try:
            async with lock:
                yield
        finally:
            async with self._inflight_locks_guard:
                cur_lock, cur_count = self._inflight_locks[key]
                if cur_count <= 1:
                    self._inflight_locks.pop(key, None)
                else:
                    self._inflight_locks[key] = (cur_lock, cur_count - 1)

    @staticmethod
    def _merge_findings(
        deterministic_findings: list[DetectedViolation],
        llm_findings: list[DetectedViolation],
    ) -> list[DetectedViolation]:
        """Merges LLM findings while guaranteeing deterministic findings are never suppressed or downgraded."""
        merged = list(deterministic_findings)
        existing_pairs = {(v.policy_id, v.turn_index) for v in deterministic_findings}
        for lf in llm_findings:
            if (lf.policy_id, lf.turn_index) in existing_pairs:
                continue
            merged.append(lf)
        return merged

    @staticmethod
    def _fetch_existing_by_key(db: Session, idempotency_key: str) -> EvaluationRecord | None:
        stmt = (
            select(EvaluationRecord)
            .options(selectinload(EvaluationRecord.violations), selectinload(EvaluationRecord.reviews))
            .where(EvaluationRecord.idempotency_key == idempotency_key)
        )
        return db.execute(stmt).scalar_one_or_none()

    async def evaluate_single(
        self,
        raw_payload: dict[str, Any],
        *,
        actor: str = "api_client",
        batch_id: str | None = None,
    ) -> PipelineSingleResult:
        normalized: NormalizedTranscript = validate_and_normalize_transcript(raw_payload)
        transcript_hash = compute_transcript_hash(normalized)
        idem_key = compute_idempotency_key(normalized, transcript_hash)

        async with self._acquire_key_lock(idem_key):
            # Fast idempotency check
            with self.session_factory() as db:
                existing = self._fetch_existing_by_key(db, idem_key)
                if existing is not None:
                    with get_write_lock():
                        AuditLogger.record(
                            db,
                            event_type="EVALUATION_REPLAYED",
                            actor=actor,
                            entity_type="evaluation",
                            entity_id=existing.id,
                            details={"call_id": existing.call_id, "idempotency_key": idem_key},
                        )
                        db.commit()
                    return PipelineSingleResult(evaluation=existing, idempotent_replay=True)

            async with self._semaphore:
                return await self._execute_and_persist(
                    normalized=normalized,
                    transcript_hash=transcript_hash,
                    idem_key=idem_key,
                    actor=actor,
                    batch_id=batch_id,
                )

    async def _execute_and_persist(
        self,
        *,
        normalized: NormalizedTranscript,
        transcript_hash: str,
        idem_key: str,
        actor: str,
        batch_id: str | None,
    ) -> PipelineSingleResult:
        start_ns = time.perf_counter_ns()
        with self.session_factory() as db:
            PolicyRepository.ensure_default_policies(db)
            policies = PolicyRepository.list_policies(db, enabled_only=True)
            ruleset_version = f"v{sum(p.version for p in policies)}-{len(policies)}"

        det_findings = self.deterministic_engine.evaluate(normalized, policies)
        llm_result = await self.llm_evaluator.evaluate(normalized, policies)
        all_findings = self._merge_findings(det_findings, llm_result.findings)
        scoring = compute_risk_and_status(all_findings)
        latency_ms = round((time.perf_counter_ns() - start_ns) / 1_000_000.0, 3)

        eval_id = f"eval-{uuid.uuid4().hex[:16]}"
        turns_json = [t.model_dump() for t in normalized.turns]

        with self.session_factory() as db:
            with get_write_lock():
                # Re-check inside write lock for strict zero-duplicate guarantee
                existing = self._fetch_existing_by_key(db, idem_key)
                if existing is not None:
                    return PipelineSingleResult(evaluation=existing, idempotent_replay=True)

                record = EvaluationRecord(
                    id=eval_id,
                    call_id=normalized.call_id,
                    idempotency_key=idem_key,
                    transcript_hash=transcript_hash,
                    agent_id=normalized.agent_id,
                    channel=normalized.channel,
                    call_timestamp=normalized.call_timestamp,
                    raw_transcript_json=turns_json,
                    turn_count=len(turns_json),
                    status="COMPLETED",
                    error_message=None,
                    compliance_status=scoring.compliance_status,
                    risk_score=scoring.risk_score,
                    highest_severity=scoring.highest_severity,
                    violation_count=len(all_findings),
                    confirmed_violation_count=scoring.confirmed_count,
                    potential_violation_count=scoring.potential_count,
                    llm_status=llm_result.status,
                    llm_notes=llm_result.notes,
                    latency_ms=latency_ms,
                    ruleset_version=ruleset_version,
                    review_status=scoring.review_status,
                    batch_id=batch_id,
                )
                db.add(record)

                for finding in all_findings:
                    v_rec = ViolationRecord(
                        id=f"viol-{uuid.uuid4().hex[:16]}",
                        evaluation_id=eval_id,
                        policy_id=finding.policy_id,
                        policy_name=finding.policy_name,
                        category=finding.category,
                        severity=finding.severity,
                        finding_type=finding.finding_type,
                        detection_source=finding.detection_source,
                        confidence=finding.confidence,
                        turn_index=finding.turn_index,
                        speaker=finding.speaker,
                        excerpt=finding.excerpt,
                        explanation=finding.explanation,
                        matched_condition=finding.matched_condition,
                    )
                    db.add(v_rec)

                AuditLogger.record(
                    db,
                    event_type="EVALUATION_CREATED",
                    actor=actor,
                    entity_type="evaluation",
                    entity_id=eval_id,
                    details={
                        "call_id": normalized.call_id,
                        "compliance_status": scoring.compliance_status,
                        "risk_score": scoring.risk_score,
                        "violation_count": len(all_findings),
                        "llm_status": llm_result.status,
                        "latency_ms": latency_ms,
                    },
                )
                try:
                    db.commit()
                except IntegrityError:
                    db.rollback()
                    existing = self._fetch_existing_by_key(db, idem_key)
                    if existing is not None:
                        return PipelineSingleResult(evaluation=existing, idempotent_replay=True)
                    raise

                loaded = self._fetch_existing_by_key(db, idem_key)
                assert loaded is not None
                return PipelineSingleResult(evaluation=loaded, idempotent_replay=False)

    async def evaluate_batch(
        self,
        raw_items: list[dict[str, Any]],
        *,
        source_format: str = "json",
        filename: str | None = None,
        actor: str = "api_client",
    ) -> dict[str, Any]:
        if len(raw_items) > self.settings.max_batch_size:
            raise TranscriptValidationError(
                f"Batch size {len(raw_items)} exceeds MAX_BATCH_SIZE={self.settings.max_batch_size}."
            )

        batch_id = f"batch-{uuid.uuid4().hex[:12]}"

        async def _process_item(idx: int, item: dict[str, Any]) -> BatchItemResult:
            if "__invalid_item__" in item:
                return BatchItemResult(
                    index=idx,
                    call_id=None,
                    status="FAILED",
                    error="Batch element must be a JSON object.",
                )
            if "__parse_error__" in item:
                return BatchItemResult(
                    index=idx,
                    call_id=str(item.get("call_id") or "") or None,
                    status="FAILED",
                    error=str(item["__parse_error__"]),
                )
            call_id = str(item.get("call_id") or "") or None
            try:
                res = await self.evaluate_single(item, actor=actor, batch_id=batch_id)
                return BatchItemResult(
                    index=idx,
                    call_id=res.evaluation.call_id,
                    status="REPLAYED" if res.idempotent_replay else "COMPLETED",
                    evaluation_id=res.evaluation.id,
                    compliance_status=res.evaluation.compliance_status,
                    risk_score=res.evaluation.risk_score,
                )
            except Exception as exc:
                # Record failed evaluation audit entry without corrupting other batch items
                with self.session_factory() as db:
                    with get_write_lock():
                        AuditLogger.record(
                            db,
                            event_type="EVALUATION_FAILED",
                            actor=actor,
                            entity_type="batch_item",
                            entity_id=f"{batch_id}:{idx}",
                            details={
                                "batch_id": batch_id,
                                "index": idx,
                                "call_id": call_id,
                                "error": str(exc),
                            },
                        )
                        db.commit()
                return BatchItemResult(
                    index=idx,
                    call_id=call_id,
                    status="FAILED",
                    error=str(exc),
                )

        item_results = await asyncio.gather(
            *(_process_item(idx, item) for idx, item in enumerate(raw_items))
        )

        succeeded = sum(1 for r in item_results if r.status == "COMPLETED")
        replayed = sum(1 for r in item_results if r.status == "REPLAYED")
        failed = sum(1 for r in item_results if r.status == "FAILED")

        with self.session_factory() as db:
            with get_write_lock():
                batch_rec = BatchJobRecord(
                    id=batch_id,
                    filename=filename,
                    source_format=source_format,
                    total_items=len(raw_items),
                    succeeded_items=succeeded,
                    replayed_items=replayed,
                    failed_items=failed,
                )
                db.add(batch_rec)
                AuditLogger.record(
                    db,
                    event_type="BATCH_COMPLETED",
                    actor=actor,
                    entity_type="batch_job",
                    entity_id=batch_id,
                    details={
                        "total": len(raw_items),
                        "succeeded": succeeded,
                        "replayed": replayed,
                        "failed": failed,
                    },
                )
                db.commit()

        return {
            "batch_id": batch_id,
            "source_format": source_format,
            "filename": filename,
            "total_items": len(raw_items),
            "succeeded_items": succeeded,
            "replayed_items": replayed,
            "failed_items": failed,
            "results": [
                {
                    "index": r.index,
                    "call_id": r.call_id,
                    "status": r.status,
                    "evaluation_id": r.evaluation_id,
                    "compliance_status": r.compliance_status,
                    "risk_score": r.risk_score,
                    "error": r.error,
                }
                for r in item_results
            ],
        }
