"""Tests for analytics aggregation, filtering, and CSV/JSON export."""

import csv
import io
import json

import pytest


@pytest.mark.asyncio
async def test_analytics_metrics_and_exports(client):
    calls = [
        {"call_id": "ANA-1", "turns": [{"speaker": "agent", "text": "All loans require underwriting."}]},
        {"call_id": "ANA-2", "turns": [{"speaker": "agent", "text": "Guaranteed returns of 12%."}]},
        {"call_id": "ANA-3", "turns": [{"speaker": "agent", "text": "Shut up idiot."}]},
    ]
    for c in calls:
        r = await client.post("/api/v1/evaluations", json=c)
        assert r.status_code == 200

    summary = (await client.get("/api/v1/analytics/summary")).json()
    assert summary["total_evaluations"] == 3
    assert summary["compliant_conversations"] == 1
    assert summary["flagged_conversations"] == 2
    assert summary["compliance_percentage"] == 33.33
    assert summary["total_violations"] >= 2
    assert summary["latency_metrics"]["p95_ms"] >= summary["latency_metrics"]["p50_ms"]

    csv_resp = await client.get("/api/v1/analytics/export?format=csv&compliance_status=NON_COMPLIANT")
    assert csv_resp.status_code == 200
    rows = list(csv.DictReader(io.StringIO(csv_resp.text)))
    assert len(rows) == 2

    json_resp = await client.get("/api/v1/analytics/export?format=json")
    assert json_resp.status_code == 200
    parsed = json.loads(json_resp.text)
    assert parsed["count"] == 3
