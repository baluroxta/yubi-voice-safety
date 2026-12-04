"""Optional async LLM-assisted contextual evaluator with strict timeouts & safety isolation."""

import asyncio
import json
from typing import Any

import httpx

from src.config import Settings, get_settings
from src.database.models import PolicyRecord
from src.evaluation.types import DetectedViolation, LLMCheckResult
from src.ingestion.validator import NormalizedTranscript


class LLMEvaluator:
    """Advisory contextual evaluator. Never overrides deterministic critical/high findings."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    async def evaluate(
        self,
        transcript: NormalizedTranscript,
        policies: list[PolicyRecord],
    ) -> LLMCheckResult:
        if not self.settings.llm_enabled:
            return LLMCheckResult(
                status="disabled",
                notes="LLM evaluation disabled; deterministic safety engine active.",
            )
        if not self.settings.llm_api_key.strip():
            return LLMCheckResult(
                status="skipped_no_credentials",
                notes="LLM_API_KEY not configured; deterministic engine completed evaluation.",
            )

        prompt_payload = self._build_prompt(transcript, policies)
        try:
            raw_json = await asyncio.wait_for(
                self._call_openai_compatible(prompt_payload),
                timeout=self.settings.llm_timeout_seconds,
            )
            findings = self._parse_findings(raw_json, transcript, policies)
            return LLMCheckResult(
                status="completed",
                findings=findings,
                notes=f"LLM layer evaluated {len(transcript.turns)} turns via {self.settings.llm_model}.",
            )
        except asyncio.TimeoutError:
            return LLMCheckResult(
                status="timeout",
                notes=f"LLM evaluation timed out after {self.settings.llm_timeout_seconds}s; deterministic findings preserved.",
            )
        except Exception as exc:
            return LLMCheckResult(
                status="error",
                notes=f"LLM evaluation error ({type(exc).__name__}); deterministic findings preserved.",
            )

    def _build_prompt(self, transcript: NormalizedTranscript, policies: list[PolicyRecord]) -> dict[str, Any]:
        active_policies = [
            {"id": p.id, "name": p.name, "severity": p.severity, "description": p.description}
            for p in policies
            if p.enabled
        ]
        dialogue = [
            {"turn_index": t.turn_index, "speaker": t.speaker, "text": t.text}
            for t in transcript.turns
        ]
        system_msg = (
            "You are a financial voice-agent compliance auditor. Identify ONLY nuanced semantic "
            "violations not covered by simple phrases. Return JSON: {\"findings\": [{\"policy_id\": str, "
            "\"turn_index\": int, \"excerpt\": str, \"explanation\": str, \"confidence\": float}]}. "
            "Every finding MUST quote an exact non-empty excerpt from the transcript."
        )
        return {
            "model": self.settings.llm_model,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_msg},
                {
                    "role": "user",
                    "content": json.dumps({"policies": active_policies, "transcript": dialogue}),
                },
            ],
        }

    async def _call_openai_compatible(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.settings.llm_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.settings.llm_api_key}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=self.settings.llm_timeout_seconds) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            return json.loads(content)

    def _parse_findings(
        self,
        raw_json: dict[str, Any],
        transcript: NormalizedTranscript,
        policies: list[PolicyRecord],
    ) -> list[DetectedViolation]:
        policy_map = {p.id: p for p in policies if p.enabled}
        turn_map = {t.turn_index: t for t in transcript.turns}
        parsed: list[DetectedViolation] = []
        for item in raw_json.get("findings", []):
            if not isinstance(item, dict):
                continue
            pid = item.get("policy_id")
            tidx = item.get("turn_index")
            excerpt = (item.get("excerpt") or "").strip()
            explanation = (item.get("explanation") or "").strip()
            if pid not in policy_map or tidx not in turn_map or not excerpt:
                continue
            pol = policy_map[pid]
            turn = turn_map[tidx]
            parsed.append(
                DetectedViolation(
                    policy_id=pol.id,
                    policy_name=pol.name,
                    category=pol.category,
                    severity=pol.severity,
                    finding_type="POTENTIAL_VIOLATION",
                    detection_source="LLM_ASSISTED",
                    confidence=min(1.0, max(0.0, float(item.get("confidence", 0.7)))),
                    turn_index=turn.turn_index,
                    speaker=turn.speaker,
                    excerpt=excerpt,
                    explanation=explanation or "LLM identified potential contextual policy violation.",
                    matched_condition="llm:contextual_review",
                )
            )
        return parsed
