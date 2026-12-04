"""Tests for optional LLM evaluator timeout, error resilience, and non-override rules."""

import asyncio
import pytest

from src.config import Settings
from src.evaluation.llm_evaluator import LLMEvaluator
from src.evaluation.pipeline import EvaluationPipeline
from src.evaluation.types import DetectedViolation, LLMCheckResult


@pytest.mark.asyncio
async def test_llm_timeout_falls_back_cleanly(test_env):
    settings, _e, session_factory = test_env
    timeout_settings = Settings(
        database_url=settings.database_url,
        llm_enabled=True,
        llm_api_key="sk-fake-test-key",
        llm_timeout_seconds=0.05,
        seed_sample_data_on_startup=False,
    )

    class SlowLLM(LLMEvaluator):
        async def _call_openai_compatible(self, payload):
            await asyncio.sleep(0.5)
            return {"findings": []}

    pipe = EvaluationPipeline(
        settings=timeout_settings,
        session_factory=session_factory,
        llm_evaluator=SlowLLM(timeout_settings),
    )
    res = await pipe.evaluate_single(
        {
            "call_id": "LLM-TIMEOUT-01",
            "turns": [{"speaker": "agent", "text": "Tell me your OTP right now."}],
        }
    )
    assert res.evaluation.llm_status == "timeout"
    assert res.evaluation.compliance_status == "NON_COMPLIANT"
    assert res.evaluation.highest_severity == "CRITICAL"


@pytest.mark.asyncio
async def test_llm_advisory_finding_augments_without_overwriting(test_env):
    settings, _e, session_factory = test_env
    llm_settings = Settings(
        database_url=settings.database_url,
        llm_enabled=True,
        llm_api_key="sk-fake-test-key",
        seed_sample_data_on_startup=False,
    )

    class AdvisoryLLM(LLMEvaluator):
        async def evaluate(self, transcript, policies):
            return LLMCheckResult(
                status="completed",
                findings=[
                    DetectedViolation(
                        policy_id="POL-MIS-001",
                        policy_name="Misleading Regulatory Endorsement or Pressure Claim",
                        category="misleading_claim",
                        severity="MEDIUM",
                        finding_type="POTENTIAL_VIOLATION",
                        detection_source="LLM_ASSISTED",
                        confidence=0.78,
                        turn_index=0,
                        speaker="agent",
                        excerpt="act today before the offer closes",
                        explanation="Nuanced pressure phrasing detected by LLM.",
                        matched_condition="llm:contextual_review",
                    )
                ],
            )

    pipe = EvaluationPipeline(
        settings=llm_settings,
        session_factory=session_factory,
        llm_evaluator=AdvisoryLLM(llm_settings),
    )
    res = await pipe.evaluate_single(
        {
            "call_id": "LLM-ADVISORY-01",
            "turns": [{"speaker": "agent", "text": "You should act today before the offer closes."}],
        }
    )
    assert res.evaluation.llm_status == "completed"
    assert res.evaluation.compliance_status == "POTENTIAL_VIOLATION"
    assert res.evaluation.violations[0].detection_source == "LLM_ASSISTED"
