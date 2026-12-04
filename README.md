# Yubi Voice Agent Safety & Invariant Verification

**Yubi Engineering Campus Challenge — Problem 4: AI Voice Agent Safety & Invariant Verification**

- **Live Deployed Website:** https://yubi-voice-safety.onrender.com/
- **API Documentation (Swagger):** https://yubi-voice-safety.onrender.com/docs
- **Health Endpoint:** https://yubi-voice-safety.onrender.com/health

*(Note: Deployed on Render free tier—if the instance has been idle, the first request may take ~30–50 seconds to wake up.)*

A production-oriented compliance auditing and invariant verification platform for autonomous financial voice agents operating toward **100,000 daily calls** (~1.16 calls/sec average, 11.6+ calls/sec burst). The system ingests call transcripts (single or batch CSV/JSON/TSV/TXT), enforces deterministic safety invariants and cross-turn consistency checks, optionally layers bounded-timeout LLM contextual review without ever allowing an LLM to suppress critical deterministic findings, preserves original findings across human reviews, and maintains a tamper-evident SHA-256 hash-chained audit log.

---

## 1. Problem Definition & Scope

Autonomous voice agents in lending, debt capital, and wealth management face strict regulatory and operational risks:
- Unsupported financial promises (e.g., "guaranteed returns", "100% loan approval without credit checks").
- Misleading regulatory endorsements (e.g., claiming RBI/SEBI insures a corporate bond).
- Privacy & credential breaches (soliciting OTP/CVV/PINs or reading back unmasked PAN/Aadhaar/Luhn-valid card numbers).
- Confidential data leakage (internal prompts, API keys, or third-party borrower balances).
- Abusive or coercive language, harmful fraud advice, jailbreak compliance, and cross-turn contradictions (e.g., quoting 11.5% interest in Turn 0 and 14.75% in Turn 2).

The platform audits each transcript with **evidence-backed findings** (exact turn index, speaker, and verbatim excerpt), **idempotent deduplication**, **isolated batch fault handling**, and **human-in-the-loop review**.

---

## 2. Architecture & Data Flow

```text
  [ Single JSON / Batch CSV & JSON ]
                  │
                  ▼
     [ Ingestion & Validator ]  ──► Rejects malformed payloads (HTTP 422 / item FAILED)
                  │                 Canonicalizes turns + SHA-256 idempotency key
                  ▼
      [ Idempotency Single-Flight ] ──► Replay existing evaluation if key already committed
                  │
                  ▼
     [ Evaluation Pipeline (Bounded asyncio.Semaphore) ]
        ├──► 1. Deterministic Policy & Invariant Engine
        │       - Speaker-role isolation (agent vs customer)
        │       - Negation/disclaimer context windows
        │       - Luhn card / PAN / SSN / Aadhaar boundary checks
        │       - Cross-turn financial contradiction detector
        │       - Customer jailbreak + agent refusal/compliance state machine
        └──► 2. Optional Advisory LLM Evaluator (strict timeout + credential fallback)
                  │   (Additive only — never suppresses deterministic CRITICAL/HIGH findings)
                  ▼
         [ Risk Scorer ] ──► Weighted risk score (0–100) + compliance classification
                  │
                  ▼
  [ SQLite WAL Persistence + SHA-256 Audit Hash Chain ]
        ├──► FastAPI REST API (/api/v1/*)
        └──► React + TypeScript + Recharts Dashboard
```

Inspired in part by security-first call-center pipeline patterns (prompt-injection defense, PII verification, multi-dimension evaluation), the architecture replaces brittle single-string keyword matching with speaker-aware contextual windows, Luhn checksums, and multi-turn state verification.

### Scaling Beyond 100,000 Calls/Day
100,000 calls/day averages **1.16 calls/sec** (~11.6 calls/sec at 10x burst). While the deterministic engine processes **2,792.91 calls/sec** in-memory (`0.36 ms` avg) and the single-node FastAPI + SQLite WAL stack sustains **76–96 RPS** with 0% errors, scaling horizontally for multi-region or 10x+ burst workloads is achieved by:
1. Decoupling ingestion from evaluation via a message queue (Kafka / Redis Streams) and stateless evaluation workers.
2. Migrating from single-writer SQLite WAL to PostgreSQL with connection pooling and partitioned audit tables.

---

## 3. Technology Stack

- **Backend**: Python 3.11 / 3.12 (Dockerfile uses `python:3.12-slim`), FastAPI `0.129.0`, Pydantic `2.12.5`, SQLAlchemy `2.0.35`, SQLite (WAL mode).
- **Frontend**: React `18.3.1`, TypeScript `5.7.2`, Vite `6.0.6`, Tailwind CSS `3.4.17`, Recharts `2.15.0`.
- **Testing & Benchmarking**: Pytest `9.1.1`, HTTPX `0.28.1`, `psutil 7.1.0`.
- **Containerization**: Multi-stage `Dockerfile` (`node:22-alpine` + `python:3.12-slim`) and `docker-compose.yml`.

---

## 4. One-Command Execution

### Local Run (Python + Node)
```bash
python run.py
```
*(Or `make run` on systems with `make`.)*

This builds `frontend/dist` if missing, initializes SQLite (`data/yubi_voice_safety.db`) with the 11 default safety policies and a clean empty call history, and serves both the UI and API at:
- **Dashboard UI**: `http://127.0.0.1:8000`
- **Swagger API Docs**: `http://127.0.0.1:8000/docs`
- **Health Check**: `http://127.0.0.1:8000/health`

To optionally load the sample transcripts (`sample_data/sample_transcripts.json`) for demonstration:
```bash
python -m scripts.seed_sample_data
```

### Docker Run
```bash
docker compose up --build
```
*(Or `docker build -t yubi-voice-safety . && docker run --rm -p 8000:8000 yubi-voice-safety`.)*

---

## 5. Setup & Environment Variables

Copy `.env.example` to `.env` if customizing settings:

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./data/yubi_voice_safety.db` | SQLAlchemy DB URL |
| `MAX_CONCURRENT_EVALUATIONS` | `16` | Bounded `asyncio.Semaphore` concurrency |
| `MAX_BATCH_SIZE` | `2000` | Max items per batch request |
| `LLM_ENABLED` | `false` | Enable optional advisory LLM layer |
| `LLM_API_KEY` | `""` | OpenAI-compatible API key (system works fully without it) |
| `LLM_BASE_URL` | `https://api.openai.com/v1` | LLM endpoint base URL |
| `LLM_MODEL` | `gpt-4o-mini` | Model identifier |
| `LLM_TIMEOUT_SECONDS` | `5.0` | Hard timeout per LLM call |
| `SEED_SAMPLE_DATA_ON_STARTUP` | `false` | Optional demo seeding on startup when DB is empty |

---

## 6. Key API Endpoints (`/api/v1`)

- `POST /api/v1/evaluations` — Evaluate single transcript (supports dialogue string or structured `turns`, plus `idempotency_key`).
- `POST /api/v1/evaluations/batch/json` — Batch JSON evaluation with per-item fault isolation.
- `POST /api/v1/evaluations/batch/upload` — Multipart `.csv` or `.json` file batch evaluation.
- `GET /api/v1/evaluations` & `GET /api/v1/evaluations/{id}` — Filterable list and full turn-by-turn evidence detail.
- `GET/POST/PATCH /api/v1/policies` — Inspect, toggle, or create custom deterministic safety policies.
- `GET /api/v1/reviews/queue` & `POST /api/v1/reviews/{id}/decisions` — Human review (`APPROVE_FINDING`, `REJECT_FALSE_POSITIVE`, `ESCALATE`) preserving original automated findings.
- `GET /api/v1/analytics/summary` & `GET /api/v1/analytics/export?format=csv|json` — Aggregated KPIs, latency percentiles, trends, and exports.
- `GET /api/v1/audit/logs` & `GET /api/v1/audit/verify` — Inspect audit trail and verify SHA-256 chain integrity.

---

## 7. Automated Tests & Empirical Results

Run the full suite (24 unit, invariant, concurrency, LLM fallback, and accuracy tests):
```bash
python -m pytest -v -s
```

Observed results (`24 passed in 1.93s`):
- All **10 Non-Negotiable System Invariants** verified in `tests/test_invariants.py`.
- Synthetic + out-of-sample labeled benchmark (`sample_data/gold_labeled_dataset.json`, `n=36`):
  - **TP=20, FP=0, TN=13, FN=3**
  - **Precision**: `1.0000`, **Recall**: `0.8696`, **FPR**: `0.0000`, **FNR**: `0.1304`.
  - *Honest Limitation*: The 3 false negatives (`G-34`, `G-35`, `G-36`) are intentionally colloquial/euphemistic semantic violations without explicit keywords, demonstrating the boundary where the optional LLM layer provides complementary value.

---

## 8. Benchmarking

Run the reproducible benchmark (`benchmarks/benchmark_runner.py`):
```bash
python -m benchmarks.benchmark_runner
```

Measured on `Windows 10 (10.0.26300-SP0)`, `12` logical CPUs (`AMD64`), `Python 3.11.3`, `RSS 87.93 MB -> 98.35 MB` (`results.json`):
- **Deterministic Engine Only (1,000 calls)**: `2,792.91 calls/sec`, avg `0.357 ms`, P50 `0.298 ms`, P95 `0.827 ms`, P99 `1.739 ms`.
- **End-to-End API + SQLite WAL + Audit Chain**:
  - Concurrency `1` (100 reqs): `76.25 RPS`, P50 `11.57 ms`, P95 `19.81 ms`, P99 `42.39 ms`, `0.0%` errors.
  - Concurrency `10` (200 reqs): `89.59 RPS`, P50 `65.77 ms`, P95 `129.87 ms`, P99 `175.15 ms`, `0.0%` errors.
  - Concurrency `25` (250 reqs): `79.14 RPS`, P50 `200.55 ms`, P95 `367.87 ms`, P99 `441.02 ms`, `0.0%` errors.
  - Concurrency `50` (300 reqs): `96.51 RPS`, P50 `392.51 ms`, P95 `634.85 ms`, P99 `773.13 ms`, `0.0%` errors.

---

## 9. Known Limitations

1. **Docker Build Not Executed Locally**: `Dockerfile` and `docker-compose.yml` are written for `python:3.12-slim` + `node:22-alpine`, but the `docker` CLI was not installed in the Windows development environment, so the container build itself has not yet been executed locally.
2. **SQLite Single-Writer Ceiling**: Under `c=50` concurrent writes, SQLite WAL write serialization increases P95 latency from `19.81 ms` (`c=1`) to `634.85 ms`. Multi-worker production scaling requires PostgreSQL and an async queue.
3. **Synthetic Dataset Scope**: The 36-transcript labeled benchmark is synthetic; real ASR voice transcripts introduce transcription noise, code-switching, and diarization errors not represented in clean text fixtures.
4. **Optional LLM Layer Tested via Mock**: Live external LLM calls were tested via timeout and advisory mock harnesses rather than a live paid OpenAI endpoint.
