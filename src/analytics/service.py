"""Analytics, metrics aggregation, historical trends, and CSV/JSON export."""

from collections import Counter, defaultdict
import csv
from datetime import datetime
import io
import json
import math
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from src.audit.logger import AuditLogger
from src.database.models import EvaluationRecord, ViolationRecord
from src.database.session import get_write_lock


def percentile(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return round(sorted_values[0], 3)
    idx = (len(sorted_values) - 1) * (pct / 100.0)
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return round(sorted_values[lo], 3)
    frac = idx - lo
    val = sorted_values[lo] * (1.0 - frac) + sorted_values[hi] * frac
    return round(val, 3)


class AnalyticsService:
    @staticmethod
    def _filtered_evaluations(
        db: Session,
        *,
        compliance_status: str | None = None,
        severity: str | None = None,
        review_status: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> list[EvaluationRecord]:
        stmt = select(EvaluationRecord).options(selectinload(EvaluationRecord.violations))
        if compliance_status:
            stmt = stmt.where(EvaluationRecord.compliance_status == compliance_status)
        if severity:
            stmt = stmt.where(EvaluationRecord.highest_severity == severity)
        if review_status:
            stmt = stmt.where(EvaluationRecord.review_status == review_status)
        if date_from:
            stmt = stmt.where(EvaluationRecord.evaluated_at >= date_from)
        if date_to:
            stmt = stmt.where(EvaluationRecord.evaluated_at <= date_to)
        stmt = stmt.order_by(EvaluationRecord.evaluated_at.asc())
        return list(db.execute(stmt).scalars().all())

    @staticmethod
    def get_summary(
        db: Session,
        *,
        compliance_status: str | None = None,
        severity: str | None = None,
        review_status: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> dict[str, Any]:
        evals = AnalyticsService._filtered_evaluations(
            db,
            compliance_status=compliance_status,
            severity=severity,
            review_status=review_status,
            date_from=date_from,
            date_to=date_to,
        )

        total = len(evals)
        compliant = sum(1 for e in evals if e.compliance_status == "COMPLIANT")
        flagged = sum(1 for e in evals if e.compliance_status != "COMPLIANT")
        pending_review = sum(1 for e in evals if e.review_status == "PENDING_REVIEW")
        compliance_pct = round((compliant / total) * 100.0, 2) if total > 0 else 0.0
        avg_risk = round(sum(e.risk_score for e in evals) / total, 2) if total > 0 else 0.0

        latencies = sorted(e.latency_ms for e in evals)
        latency_stats = {
            "avg_ms": round(sum(latencies) / len(latencies), 3) if latencies else 0.0,
            "p50_ms": percentile(latencies, 50),
            "p95_ms": percentile(latencies, 95),
            "p99_ms": percentile(latencies, 99),
            "max_ms": round(max(latencies), 3) if latencies else 0.0,
        }

        severity_counts: Counter[str] = Counter()
        policy_counts: dict[str, dict[str, Any]] = {}
        status_counts: Counter[str] = Counter()
        daily_buckets: dict[str, dict[str, Any]] = defaultdict(
            lambda: {"date": "", "total": 0, "compliant": 0, "flagged": 0, "avg_risk_sum": 0.0}
        )

        for ev in evals:
            status_counts[ev.compliance_status] += 1
            day_key = ev.evaluated_at.strftime("%Y-%m-%d")
            bucket = daily_buckets[day_key]
            bucket["date"] = day_key
            bucket["total"] += 1
            bucket["avg_risk_sum"] += ev.risk_score
            if ev.compliance_status == "COMPLIANT":
                bucket["compliant"] += 1
            else:
                bucket["flagged"] += 1

            for viol in ev.violations:
                severity_counts[viol.severity] += 1
                if viol.policy_id not in policy_counts:
                    policy_counts[viol.policy_id] = {
                        "policy_id": viol.policy_id,
                        "policy_name": viol.policy_name,
                        "category": viol.category,
                        "severity": viol.severity,
                        "count": 0,
                    }
                policy_counts[viol.policy_id]["count"] += 1

        violations_by_severity = [
            {"severity": sev, "count": severity_counts.get(sev, 0)}
            for sev in ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
        ]

        policy_distribution = sorted(
            policy_counts.values(), key=lambda x: x["count"], reverse=True
        )

        trends = []
        for day_key in sorted(daily_buckets.keys()):
            b = daily_buckets[day_key]
            trends.append(
                {
                    "date": b["date"],
                    "total": b["total"],
                    "compliant": b["compliant"],
                    "flagged": b["flagged"],
                    "compliance_rate": round((b["compliant"] / b["total"]) * 100.0, 2) if b["total"] else 0.0,
                    "avg_risk_score": round(b["avg_risk_sum"] / b["total"], 2) if b["total"] else 0.0,
                }
            )

        return {
            "total_evaluations": total,
            "compliant_conversations": compliant,
            "flagged_conversations": flagged,
            "pending_review_count": pending_review,
            "compliance_percentage": compliance_pct,
            "average_risk_score": avg_risk,
            "total_violations": sum(severity_counts.values()),
            "status_breakdown": dict(status_counts),
            "violations_by_severity": violations_by_severity,
            "policy_distribution": policy_distribution,
            "latency_metrics": latency_stats,
            "trends": trends,
        }

    @staticmethod
    def export_report(
        db: Session,
        *,
        export_format: str = "json",
        compliance_status: str | None = None,
        severity: str | None = None,
        review_status: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        actor: str = "api_client",
    ) -> tuple[str, str]:
        evals = AnalyticsService._filtered_evaluations(
            db,
            compliance_status=compliance_status,
            severity=severity,
            review_status=review_status,
            date_from=date_from,
            date_to=date_to,
        )

        rows: list[dict[str, Any]] = []
        for ev in evals:
            rows.append(
                {
                    "evaluation_id": ev.id,
                    "call_id": ev.call_id,
                    "agent_id": ev.agent_id or "",
                    "evaluated_at": ev.evaluated_at.isoformat(),
                    "compliance_status": ev.compliance_status,
                    "risk_score": ev.risk_score,
                    "highest_severity": ev.highest_severity,
                    "violation_count": ev.violation_count,
                    "confirmed_violation_count": ev.confirmed_violation_count,
                    "potential_violation_count": ev.potential_violation_count,
                    "review_status": ev.review_status,
                    "llm_status": ev.llm_status,
                    "latency_ms": ev.latency_ms,
                    "violated_policy_ids": ";".join(sorted({v.policy_id for v in ev.violations})),
                    "evidence_excerpts": " | ".join(v.excerpt for v in ev.violations),
                }
            )

        with get_write_lock():
            AuditLogger.record(
                db,
                event_type="REPORT_EXPORTED",
                actor=actor,
                entity_type="report",
                entity_id=f"export-{export_format}",
                details={"format": export_format, "record_count": len(rows)},
            )
            db.commit()

        fmt = export_format.lower()
        if fmt == "csv":
            buf = io.StringIO()
            fieldnames = [
                "evaluation_id",
                "call_id",
                "agent_id",
                "evaluated_at",
                "compliance_status",
                "risk_score",
                "highest_severity",
                "violation_count",
                "confirmed_violation_count",
                "potential_violation_count",
                "review_status",
                "llm_status",
                "latency_ms",
                "violated_policy_ids",
                "evidence_excerpts",
            ]
            writer = csv.DictWriter(buf, fieldnames=fieldnames)
            writer.writeheader()
            for r in rows:
                safe_row = {
                    k: (f"'{v}" if isinstance(v, str) and v.startswith(("=", "@")) else v)
                    for k, v in r.items()
                }
                writer.writerow(safe_row)
            return buf.getvalue(), "text/csv"

        if fmt == "json":
            return json.dumps({"count": len(rows), "records": rows}, indent=2), "application/json"

        raise ValueError("Unsupported export format. Expected 'csv' or 'json'.")
