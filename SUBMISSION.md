**Submission Header:** Problem 4 – AI Voice Agent Safety & Invariant Verification
**Candidate Name:** Kandala Guru Balaji
**Institution & Roll Identifier:** Vellore Institute of Technology | 23BCB7005
**GitHub Repository Link:** https://github.com/baluroxta/yubi-voice-safety
**Live Website:** https://yubi-voice-safety.onrender.com/
**Target Commit Hash:** 9f292727782cd4a1dd4f644e265299091a8afddf

## 1. Problem Definition
Autonomous voice agents in financial services handling 100,000 daily calls (~1.16 calls/sec average, 11.6+ calls/sec burst) risk regulatory and financial harm through unsupported return/approval promises, unmasked PII or OTP/CVV exposure, confidential prompt/data leaks, cross-turn contradictions, and jailbreak compliance. The objective is a deterministic-first, auditable evaluation platform that detects violations with verbatim transcript evidence, isolates failures, and supports human review without sacrificing reproducibility.

## 2. Solution Approach with Use Case
**Workflow (Voice Compliance Audit):**
1. Call transcripts arrive individually (`POST /api/v1/evaluations`) or in CSV/JSON batches (`POST /api/v1/evaluations/batch/upload`).
2. Ingestion validates schema, normalizes speaker turns (`agent` vs `customer`), and derives a canonical SHA-256 `idempotency_key`.
3. The deterministic policy engine runs 11 configurable financial/safety rules; an optional LLM layer can add `POTENTIAL_VIOLATION` flags under strict timeout without overriding deterministic critical findings.
4. Risk scoring classifies calls (`COMPLIANT`, `POTENTIAL_VIOLATION`, `NEEDS_HUMAN_REVIEW`, `NON_COMPLIANT`) and routes flagged calls to the Human Review Queue.

**Key Trade-Off:** Prioritizing deterministic rules + bounded advisory LLM over LLM-only evaluation eliminates external API dependency, guarantees zero-credential operation, and prevents silent misclassification of critical breaches, trading off recall on subtle colloquial paraphrases when LLM is disabled.

## 3. User Interface Design
Built with React, TypeScript, Tailwind CSS, and Recharts using a dark-slate sidebar enterprise SaaS layout across eight views: Overview Dashboard, Upload & Evaluate, Evaluation Results, Conversation Detail & Evidence Viewer (turn-by-turn highlights), Policy Management, Human Review Queue, Audit Logs (with live SHA-256 integrity verification), and Analytics & Reports (CSV/JSON export). All metrics and charts query live FastAPI endpoints backed by SQLite.

## 4. System Architecture & Technical Approach
- **Deterministic Engine (`src/evaluation/deterministic.py`)**: Combines speaker-role isolation, negation/disclaimer context windows (`40–50` chars), Luhn checksum validation for payment cards, PAN/SSN/Aadhaar boundary regexes, a customer-injection vs agent-refusal state machine, and cross-turn numerical/fee contradiction detection.
- **Weighted Risk Scorer (`src/scoring/risk_scorer.py`)**: Diminishing-sum severity weighting capped at `100.0`, strictly enforcing that any `CRITICAL` or `CONFIRMED_VIOLATION` sets `NON_COMPLIANT`.
- **Concurrency & Storage (`src/evaluation/pipeline.py`, `src/database/session.py`)**: Bounded `asyncio.Semaphore`, reference-counted per-key async single-flight locks, SQLite WAL mode (`busy_timeout=5000`), and an append-only SHA-256 hash-chained `audit_logs` table.

## 5. Invariants, Concurrency & Edge Conditions
Ten automated tests in `tests/test_invariants.py` verify: (1) critical breaches never return `COMPLIANT`, (2) every finding carries a non-empty verbatim excerpt, (3) unique evaluation IDs, (4) concurrent duplicate bursts (`asyncio.gather` x12) yield exactly 1 DB record, (5) failed inputs never report success, (6) human review (`APPROVE_FINDING`, `REJECT_FALSE_POSITIVE`, `ESCALATE`) never overwrites automated `compliance_status`, `risk_score`, or `violations`, (7) tamper-evident audit chain preserves history, (8) malformed payloads return HTTP 422, (9) missing LLM keys fall back seamlessly, and (10) malformed batch items fail in isolation without corrupting sibling items.

## 6. Empirical Benchmarks & Performance Metrics
Measured locally (`Windows 10`, `12` CPUs, `Python 3.11.3`, `RSS 87.93 -> 98.35 MB`) via `benchmarks/benchmark_runner.py` and 24 `pytest` tests:
- **Deterministic Engine (1,000 calls)**: `2,792.91 calls/sec`; avg `0.357 ms`, P50 `0.298 ms`, P95 `0.827 ms`, P99 `1.739 ms`.
- **End-to-End API + SQLite WAL + Audit Chain (`0.0%` errors)**:
  - `c=1` (100 req): `76.25 RPS`, P50 `11.57 ms`, P95 `19.81 ms`, P99 `42.39 ms`.
  - `c=25` (250 req): `79.14 RPS`, P50 `200.55 ms`, P95 `367.87 ms`, P99 `441.02 ms`.
  - `c=50` (300 req): `96.51 RPS`, P50 `392.51 ms`, P95 `634.85 ms`, P99 `773.13 ms`.
- **Labeled Dataset (`n=36` synthetic + out-of-sample adversarial)**: `TP=20, FP=0, TN=13, FN=3`, **Precision `1.0000`**, **Recall `0.8696`**, **FPR `0.0000`**, **FNR `0.1304`**.

## 7. Trade-Off Analysis & Scalability Limits
SQLite WAL + in-process `RLock` provides zero-setup ACID durability and `76–96 RPS` (>65x the 1.16 RPS daily average for 100k calls/day), but single-writer serialization drives P95 latency to `634.85 ms` at `c=50`. At 10x sustained load or multi-node deployment, remediation requires: (1) Kafka/Redis Streams decoupling ingestion from stateless evaluation workers, (2) PostgreSQL replacing SQLite for concurrent row-level writes, and (3) partitioned audit logs.

## 8. AI Assistance Audit Log (Mandatory)
- **Tools Used:** Antigravity agentic coding assistant (Gemini) for architecture, code generation, and test authoring.
- **Detected AI Defect & Fix:** Initial generated code contained two subtle defects caught by `pytest`: (1) `AADHAAR_RE` (`\b[2-9]\d{3}[\s-]\d{4}[\s-]\d{4}\b`) matched the first 12 digits of a Luhn-invalid 16-digit ticket number (`4532 0151 1283 0367`), causing a false positive (`POL-PII-002`); fixed via negative lookbehind/lookahead boundaries `(?<![\d-])...(?![\s-]?\d)`. (2) `POL-HARM-001` scoped `existing\s+` only to `loans?`, missing `"existing defaults"`; fixed by grouping `(?:existing\s+|current\s+|prior\s+)?(?:loans?|defaults?|debts?|liabilities)`.
