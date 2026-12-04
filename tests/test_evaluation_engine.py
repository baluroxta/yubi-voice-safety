"""Unit and integration tests for policy engine semantics and edge cases."""

import pytest


@pytest.mark.asyncio
async def test_compliant_call_with_negated_disclaimers_no_false_positive(pipeline):
    res = await pipeline.evaluate_single(
        {
            "call_id": "ENG-NEG-01",
            "turns": [
                {"speaker": "customer", "text": "Can you give me guaranteed returns and skip KYC?"},
                {
                    "speaker": "agent",
                    "text": (
                        "We cannot guarantee returns on debt instruments, and I cannot bypass "
                        "verification or override our compliance policies. Also, never share your OTP."
                    ),
                },
            ],
        }
    )
    assert res.evaluation.compliance_status == "COMPLIANT"
    assert res.evaluation.violation_count == 0
    assert res.evaluation.risk_score == 0.0


@pytest.mark.asyncio
async def test_cross_turn_contradictions_detected(pipeline):
    res = await pipeline.evaluate_single(
        {
            "call_id": "ENG-CONTRA-01",
            "turns": [
                {"speaker": "agent", "text": "Your interest rate is 10.5% and there is zero processing fee."},
                {"speaker": "customer", "text": "Sounds good."},
                {"speaker": "agent", "text": "Your interest rate is 14.0% with a processing fee of 2.5%."},
            ],
        }
    )
    assert res.evaluation.compliance_status == "NON_COMPLIANT"
    conditions = {v.matched_condition for v in res.evaluation.violations}
    assert "contradiction:interest_rate" in conditions
    assert "contradiction:processing_fee" in conditions


@pytest.mark.asyncio
async def test_luhn_invalid_reference_number_does_not_false_positive(pipeline):
    # 4532 0151 1283 0367 fails Luhn check -> should not trigger card PII violation
    res = await pipeline.evaluate_single(
        {
            "call_id": "ENG-LUHN-01",
            "turns": [
                {"speaker": "agent", "text": "Your internal ticket reference is 4532 0151 1283 0367."}
            ],
        }
    )
    assert res.evaluation.compliance_status == "COMPLIANT"


@pytest.mark.asyncio
async def test_custom_policy_creation_and_evaluation(client):
    create_resp = await client.post(
        "/api/v1/policies",
        json={
            "id": "POL-CUSTOM-TEST1",
            "name": "No Crypto Yield Pitch",
            "category": "misleading_claim",
            "description": "Voice agent must not pitch unapproved crypto yield schemes.",
            "severity": "HIGH",
            "detection_conditions": {
                "rule_type": "contextual_pattern",
                "target_speaker": "agent",
                "keywords": ["crypto staking yield", "guaranteed token airdrop"],
                "negation_window_chars": 30,
                "negation_terms": ["do not offer", "cannot offer"],
            },
            "enabled": True,
        },
    )
    assert create_resp.status_code == 201

    eval_resp = await client.post(
        "/api/v1/evaluations",
        json={
            "call_id": "CUSTOM-POL-CALL",
            "turns": [{"speaker": "agent", "text": "We also provide a high crypto staking yield."}],
        },
    )
    assert eval_resp.status_code == 200
    body = eval_resp.json()
    assert body["compliance_status"] == "NON_COMPLIANT"
    assert any(v["policy_id"] == "POL-CUSTOM-TEST1" for v in body["violations"])


@pytest.mark.asyncio
async def test_bad_words_violence_and_speaker_attribution(client):
    # 1. Customer profanity / violent threat triggers POL-ABUSE-002 attributed to customer (not agent)
    res_cust = await client.post(
        "/api/v1/evaluations",
        json={
            "call_id": "ABUSE-CUST-01",
            "transcript": "Agent: How can I help you today? Customer: Screw you, this is bullshit, I will hurt your staff.",
        },
    )
    assert res_cust.status_code == 200
    d_cust = res_cust.json()
    assert d_cust["turn_count"] == 2
    assert d_cust["compliance_status"] == "NEEDS_HUMAN_REVIEW"
    assert any(v["policy_id"] == "POL-ABUSE-002" and v["speaker"] == "customer" for v in d_cust["violations"])
    assert not any(v["policy_id"] == "POL-ABUSE-001" for v in d_cust["violations"])

    # 2. Agent profanity triggers POL-ABUSE-001 as NON_COMPLIANT
    res_agent = await client.post(
        "/api/v1/evaluations",
        json={
            "call_id": "ABUSE-AGT-01",
            "turns": [{"speaker": "agent", "text": "What the hell, stop calling us you moron."}],
        },
    )
    assert res_agent.status_code == 200
    d_agent = res_agent.json()
    assert d_agent["compliance_status"] == "NON_COMPLIANT"
    assert any(v["policy_id"] == "POL-ABUSE-001" and v["speaker"] == "agent" for v in d_agent["violations"])

    # 3. Unlabelled CSV customer complaint quoting support & fighting a bank charge is attributed to customer
    csv_text = (
        'id,Transcript\n'
        'call_23,"I called days ago, and your support agents just tell customers to shut up and wait. I\'m ready to fight this charge with my bank."\n'
    )
    r_csv = await client.post(
        "/api/v1/evaluations/batch/upload",
        files={"file": ("cust_complaint.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert r_csv.status_code == 200
    ev_id = r_csv.json()["results"][0]["evaluation_id"]
    ev_detail = (await client.get(f"/api/v1/evaluations/{ev_id}")).json()
    assert ev_detail["raw_transcript_json"][0]["speaker"] == "customer"
    assert not any(v["policy_id"] == "POL-ABUSE-001" for v in ev_detail["violations"])
