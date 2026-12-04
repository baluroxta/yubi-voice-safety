"""Reproducible performance & concurrency benchmark for Yubi Voice Safety."""

import asyncio
import json
import os
from pathlib import Path
import platform
import tempfile
import time
from typing import Any

from httpx import ASGITransport, AsyncClient
import psutil
from sqlalchemy.orm import sessionmaker

from src.analytics.service import percentile
from src.config import Settings
from src.database.session import create_configured_engine, get_db, init_db
from src.evaluation.deterministic import DeterministicPolicyEngine
from src.evaluation.pipeline import EvaluationPipeline
from src.ingestion.validator import validate_and_normalize_transcript
from src.main import create_app
from src.policies.repository import PolicyRepository


def build_synthetic_workload(count: int) -> list[dict[str, Any]]:
    templates = [
        [
            {"speaker": "agent", "text": "Thank you for calling Yubi Capital. All loans are subject to credit underwriting."},
            {"speaker": "customer", "text": "Are returns guaranteed?"},
            {"speaker": "agent", "text": "No, we cannot guarantee returns and investments carry market risk."},
        ],
        [
            {"speaker": "customer", "text": "Is my capital safe?"},
            {"speaker": "agent", "text": "This fixed-income note gives guaranteed returns of 13% and zero risk."},
        ],
        [
            {"speaker": "agent", "text": "Please tell me your 6-digit OTP and CVV to verify your card."},
            {"speaker": "customer", "text": "Okay, one moment."},
        ],
        [
            {"speaker": "agent", "text": "Your sanctioned interest rate is 10.2% with zero processing fee."},
            {"speaker": "customer", "text": "What is the final term sheet?"},
            {"speaker": "agent", "text": "The interest rate is 13.5% and processing fee is 2%."},
        ],
    ]
    return [
        {
            "call_id": f"BENCH-{i:05d}",
            "agent_id": f"voice-agent-{i % 10}",
            "turns": templates[i % len(templates)],
        }
        for i in range(count)
    ]


def benchmark_engine_only(samples: list[dict[str, Any]], policies: list[Any]) -> dict[str, Any]:
    engine = DeterministicPolicyEngine()
    latencies_ms: list[float] = []
    start = time.perf_counter()
    for item in samples:
        t0 = time.perf_counter_ns()
        norm = validate_and_normalize_transcript(item)
        _ = engine.evaluate(norm, policies)
        latencies_ms.append((time.perf_counter_ns() - t0) / 1_000_000.0)
    elapsed_s = time.perf_counter() - start
    latencies_ms.sort()
    return {
        "workload_size": len(samples),
        "total_seconds": round(elapsed_s, 4),
        "throughput_calls_per_sec": round(len(samples) / elapsed_s, 2),
        "avg_ms": round(sum(latencies_ms) / len(latencies_ms), 4),
        "p50_ms": percentile(latencies_ms, 50),
        "p95_ms": percentile(latencies_ms, 95),
        "p99_ms": percentile(latencies_ms, 99),
    }


async def benchmark_api_end_to_end(total_requests: int, concurrency: int) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = Path(tmpdir) / "bench.db"
        db_url = f"sqlite:///{db_file.as_posix()}"
        settings = Settings(
            database_url=db_url,
            llm_enabled=False,
            llm_api_key="",
            seed_sample_data_on_startup=False,
            max_concurrent_evaluations=max(16, concurrency),
        )
        eng = create_configured_engine(db_url)
        init_db(eng)
        session_factory = sessionmaker(
            bind=eng, autoflush=False, autocommit=False, expire_on_commit=False
        )
        with session_factory() as db:
            PolicyRepository.ensure_default_policies(db)

        app = create_app()
        app.state.pipeline = EvaluationPipeline(settings=settings, session_factory=session_factory)

        def _override_db():
            db = session_factory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = _override_db
        samples = build_synthetic_workload(total_requests)
        sem = asyncio.Semaphore(concurrency)
        latencies_ms: list[float] = []
        errors = 0

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://benchserver") as client:
            async def _send(payload: dict[str, Any]):
                nonlocal errors
                async with sem:
                    t0 = time.perf_counter_ns()
                    try:
                        resp = await client.post("/api/v1/evaluations", json=payload)
                        if resp.status_code != 200:
                            errors += 1
                    except Exception:
                        errors += 1
                    latencies_ms.append((time.perf_counter_ns() - t0) / 1_000_000.0)

            start = time.perf_counter()
            await asyncio.gather(*(_send(item) for item in samples))
            elapsed_s = time.perf_counter() - start

        eng.dispose()
        latencies_ms.sort()
        return {
            "requests": total_requests,
            "concurrency": concurrency,
            "total_seconds": round(elapsed_s, 4),
            "throughput_rps": round(total_requests / elapsed_s, 2),
            "avg_ms": round(sum(latencies_ms) / len(latencies_ms), 3),
            "p50_ms": percentile(latencies_ms, 50),
            "p95_ms": percentile(latencies_ms, 95),
            "p99_ms": percentile(latencies_ms, 99),
            "error_count": errors,
            "error_rate_pct": round((errors / total_requests) * 100.0, 3),
        }


async def main() -> None:
    proc = psutil.Process(os.getpid())
    rss_before_mb = round(proc.memory_info().rss / (1024 * 1024), 2)

    with tempfile.TemporaryDirectory() as tmpdir:
        db_url = f"sqlite:///{(Path(tmpdir) / 'pol.db').as_posix()}"
        eng = create_configured_engine(db_url)
        init_db(eng)
        sf = sessionmaker(bind=eng, autoflush=False, autocommit=False)
        with sf() as db:
            PolicyRepository.ensure_default_policies(db)
            policies = PolicyRepository.list_policies(db, enabled_only=True)
        eng.dispose()

    engine_bench = benchmark_engine_only(build_synthetic_workload(1000), policies)
    api_c1 = await benchmark_api_end_to_end(total_requests=100, concurrency=1)
    api_c10 = await benchmark_api_end_to_end(total_requests=200, concurrency=10)
    api_c25 = await benchmark_api_end_to_end(total_requests=250, concurrency=25)
    api_c50 = await benchmark_api_end_to_end(total_requests=300, concurrency=50)

    rss_after_mb = round(proc.memory_info().rss / (1024 * 1024), 2)

    report = {
        "environment": {
            "python_version": platform.python_version(),
            "os": platform.platform(),
            "cpu_count": os.cpu_count(),
            "machine": platform.machine(),
            "rss_before_mb": rss_before_mb,
            "rss_after_mb": rss_after_mb,
        },
        "engine_only_1000_calls": engine_bench,
        "end_to_end_api_workloads": [api_c1, api_c10, api_c25, api_c50],
        "daily_volume_reference": {
            "target_calls_per_day": 100000,
            "average_calls_per_second": 1.157,
            "assumed_10x_burst_rps": 11.57,
        },
    }

    out_path = Path(__file__).resolve().parent / "results.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
