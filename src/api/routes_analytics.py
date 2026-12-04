"""Analytics and export routes."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from src.analytics.service import AnalyticsService
from src.database.session import get_db

router = APIRouter(prefix="/analytics", tags=["Analytics"])


def _parse_iso_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(raw)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Invalid datetime filter '{value}'.") from exc


@router.get("/summary")
def analytics_summary(
    compliance_status: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    review_status: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    return AnalyticsService.get_summary(
        db,
        compliance_status=compliance_status,
        severity=severity,
        review_status=review_status,
        date_from=_parse_iso_dt(date_from),
        date_to=_parse_iso_dt(date_to),
    )


@router.get("/export")
def export_analytics(
    format: str = Query(default="json", pattern=r"^(json|csv)$"),
    compliance_status: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    review_status: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    content, media_type = AnalyticsService.export_report(
        db,
        export_format=format,
        compliance_status=compliance_status,
        severity=severity,
        review_status=review_status,
        date_from=_parse_iso_dt(date_from),
        date_to=_parse_iso_dt(date_to),
    )
    ext = "csv" if format == "csv" else "json"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="yubi_safety_report.{ext}"'},
    )
