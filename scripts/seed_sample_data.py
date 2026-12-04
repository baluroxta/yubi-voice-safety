"""Seed default policies and sample evaluation transcripts idempotently."""

import asyncio
import json
from pathlib import Path

from sqlalchemy import func, select

from src.database.models import EvaluationRecord
from src.database.session import SessionLocal, init_db
from src.evaluation.pipeline import EvaluationPipeline
from src.policies.repository import PolicyRepository


async def seed_if_empty(sample_path: Path | None = None) -> int:
    init_db()
    with SessionLocal() as db:
        PolicyRepository.ensure_default_policies(db)
        existing_evals = db.execute(select(func.count(EvaluationRecord.id))).scalar_one()
        if existing_evals > 0:
            return 0

    target = sample_path or (Path(__file__).resolve().parent.parent / "sample_data" / "sample_transcripts.json")
    if not target.exists():
        return 0

    items = json.loads(target.read_text(encoding="utf-8"))
    pipeline = EvaluationPipeline()
    result = await pipeline.evaluate_batch(items, source_format="json", filename=target.name, actor="startup_seeder")
    return int(result["succeeded_items"])


if __name__ == "__main__":
    count = asyncio.run(seed_if_empty())
    print(f"Seeded {count} sample evaluations.")
