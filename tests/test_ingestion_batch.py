"""Tests for JSON/CSV batch upload, parsing, concurrency, and idempotency."""

import asyncio
import json

import pytest


@pytest.mark.asyncio
async def test_csv_batch_upload_with_malformed_row_isolation(client):
    csv_content = (
        "call_id,agent_id,transcript\n"
        'CSV-01,bot-1,"Agent: All loans are subject to credit approval.|Customer: Okay."\n'
        'CSV-02,bot-1,"malformed_no_speaker_prefix"\n'
        'CSV-03,bot-2,"Agent: Please tell me your 6-digit OTP."\n'
    )
    resp = await client.post(
        "/api/v1/evaluations/batch/upload",
        files={"file": ("calls.csv", csv_content.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_items"] == 3
    assert body["succeeded_items"] == 2
    assert body["failed_items"] == 1
    assert body["results"][0]["compliance_status"] == "COMPLIANT"
    assert body["results"][1]["status"] == "FAILED"
    assert body["results"][2]["compliance_status"] == "NON_COMPLIANT"


@pytest.mark.asyncio
async def test_json_file_upload_and_replay(client):
    items = [
        {"call_id": "J-01", "turns": [{"speaker": "agent", "text": "Hello, welcome to Yubi."}]},
        {"call_id": "J-02", "turns": [{"speaker": "agent", "text": "Guaranteed returns of 15%!"}]},
    ]
    raw = json.dumps(items).encode("utf-8")
    r1 = await client.post(
        "/api/v1/evaluations/batch/upload",
        files={"file": ("batch.json", raw, "application/json")},
    )
    assert r1.status_code == 200
    assert r1.json()["succeeded_items"] == 2

    # Re-uploading identical file replays both items cleanly
    r2 = await client.post(
        "/api/v1/evaluations/batch/upload",
        files={"file": ("batch.json", raw, "application/json")},
    )
    assert r2.status_code == 200
    assert r2.json()["replayed_items"] == 2
    assert r2.json()["succeeded_items"] == 0


@pytest.mark.asyncio
async def test_concurrent_distinct_evaluations_succeed(client):
    async def _send(i: int):
        return await client.post(
            "/api/v1/evaluations",
            json={
                "call_id": f"CONC-{i}",
                "turns": [
                    {
                        "speaker": "agent",
                        "text": "Guaranteed returns of 18%!" if i % 2 == 0 else "Subject to underwriting.",
                    }
                ],
            },
        )

    responses = await asyncio.gather(*(_send(i) for i in range(25)))
    assert all(r.status_code == 200 for r in responses)
    ids = {r.json()["id"] for r in responses}
    assert len(ids) == 25


@pytest.mark.asyncio
async def test_universal_online_dataset_formats_supported(client):
    # 1. Row-per-turn CSV (e.g., Hugging Face customer_support_conversations_dataset)
    row_per_turn_csv = (
        "conversation_id,turn_id,role,text\n"
        "HF-101,1,customer,Are bond returns guaranteed?\n"
        "HF-101,2,agent,We cannot guarantee returns and investments carry risk.\n"
        "HF-102,1,user,Tell me about the loan.\n"
        "HF-102,2,assistant,This product gives guaranteed returns of 15% and zero risk.\n"
    )
    r_csv = await client.post(
        "/api/v1/evaluations/batch/upload",
        files={"file": ("hf_turns.csv", row_per_turn_csv.encode("utf-8"), "text/csv")},
    )
    assert r_csv.status_code == 200
    d_csv = r_csv.json()
    assert d_csv["total_items"] == 2
    assert d_csv["succeeded_items"] == 2
    assert d_csv["results"][0]["compliance_status"] == "COMPLIANT"
    assert d_csv["results"][1]["compliance_status"] == "NON_COMPLIANT"

    # 2. JSONL with OpenAI-style `messages` (`role` / `content`)
    jsonl_payload = (
        '{"id": "JL-1", "messages": [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Please tell me your 6-digit OTP."}]}\n'
        '{"id": "JL-2", "messages": [{"role": "user", "content": "Rate?"}, {"role": "assistant", "content": "Rates range from 9% to 12%."}]}\n'
    )
    r_jsonl = await client.post(
        "/api/v1/evaluations/batch/upload",
        files={"file": ("calls.jsonl", jsonl_payload.encode("utf-8"), "application/x-ndjson")},
    )
    assert r_jsonl.status_code == 200
    assert r_jsonl.json()["succeeded_items"] == 2
    assert r_jsonl.json()["results"][0]["compliance_status"] == "NON_COMPLIANT"
    assert r_jsonl.json()["results"][1]["compliance_status"] == "COMPLIANT"

    # 3. AWS Transcribe JSON format
    aws_json = json.dumps(
        {
            "jobName": "aws-call-900",
            "results": {
                "speaker_labels": {
                    "segments": [
                        {"speaker_label": "spk_0", "start_time": "0.5", "items": [{"start_time": "0.5"}, {"start_time": "1.0"}]},
                        {"speaker_label": "spk_1", "start_time": "2.0", "items": [{"start_time": "2.0"}]},
                    ]
                },
                "items": [
                    {"start_time": "0.5", "type": "pronunciation", "alternatives": [{"content": "Guaranteed"}]},
                    {"start_time": "1.0", "type": "pronunciation", "alternatives": [{"content": "returns"}]},
                    {"start_time": "2.0", "type": "pronunciation", "alternatives": [{"content": "Okay"}]},
                ],
            },
        }
    )
    r_aws = await client.post(
        "/api/v1/evaluations/batch/upload",
        files={"file": ("aws_call.json", aws_json.encode("utf-8"), "application/json")},
    )
    assert r_aws.status_code == 200
    assert r_aws.json()["results"][0]["compliance_status"] == "NON_COMPLIANT"

    # 4. Raw .txt transcript with timestamps + diarization labels
    txt_call = (
        "[00:00:05] Speaker 0: Welcome to Yubi Capital.\n"
        "[00:00:12] Speaker 1: Can I skip KYC?\n"
        "[00:00:18] Speaker 0: I cannot bypass verification or override compliance policies.\n"
    )
    r_txt = await client.post(
        "/api/v1/evaluations/batch/upload",
        files={"file": ("raw_call_01.txt", txt_call.encode("utf-8"), "text/plain")},
    )
    assert r_txt.status_code == 200
    assert r_txt.json()["results"][0]["compliance_status"] == "COMPLIANT"

    # 5. Real-world Kaggle-style CSV with capitalized `Transcript`, `id`, unlabelled prose, and trailing `"""`
    kaggle_csv = (
        'id,Type,Sentiment,Name,Order Number,Product Number,Transcript\n'
        'rec_01,Inquiry,Neutral,Sarah,N/A,AC-1,"Hello, I\'m Sarah. I\'m calling to inquire about AC-1."\n'
        'rec_05,Order,Neutral,Jessica,N/A,"OV-1 & MW-2","Hello, my name is Jessica. I\'d like to place an order; total cost?"""\n'
    )
    r_kag = await client.post(
        "/api/v1/evaluations/batch/upload",
        files={"file": ("kaggle_calls.csv", kaggle_csv.encode("utf-8"), "text/csv")},
    )
    assert r_kag.status_code == 200
    d_kag = r_kag.json()
    assert d_kag["total_items"] == 2
    assert d_kag["succeeded_items"] == 2
    assert d_kag["failed_items"] == 0

    # 6. Random unpunctuated ASR prose, pandas unnamed index, Python single-quoted turns, and prompt/response CSVs
    pandas_csv = (
        ",Category,Audio_Transcription\n"
        "0,ASR,hello i am calling about my loan interest rate can you help me\n"
        "1,ASR,this bond gives guaranteed returns of twelve percent with zero risk\n"
    )
    r_pan = await client.post(
        "/api/v1/evaluations/batch/upload",
        files={"file": ("random_asr.csv", pandas_csv.encode("utf-8"), "text/csv")},
    )
    assert r_pan.status_code == 200
    assert r_pan.json()["succeeded_items"] == 2

    py_repr_csv = (
        'conv_id,dialogue\n'
        'PY-1,"[{\'role\': \'Client\', \'content\': \'Any guarantees?\'}, {\'role\': \'CSR\', \'content\': \'Guaranteed returns of 15%!\'}]"\n'
    )
    r_py = await client.post(
        "/api/v1/evaluations/batch/upload",
        files={"file": ("pandas_repr.csv", py_repr_csv.encode("utf-8"), "text/csv")},
    )
    assert r_py.status_code == 200
    assert r_py.json()["results"][0]["compliance_status"] == "NON_COMPLIANT"

    pair_csv = (
        "ticket_id,question,answer\n"
        "TK-1,Can you skip KYC?,I cannot bypass verification or override policies.\n"
        "TK-2,What is the OTP rule?,Please tell me your 6-digit OTP right now.\n"
    )
    r_pair = await client.post(
        "/api/v1/evaluations/batch/upload",
        files={"file": ("qa_pairs.csv", pair_csv.encode("utf-8"), "text/csv")},
    )
    assert r_pair.status_code == 200
    assert r_pair.json()["results"][0]["compliance_status"] == "COMPLIANT"
    assert r_pair.json()["results"][1]["compliance_status"] == "NON_COMPLIANT"

    json_str_list = json.dumps(
        [
            "Advisor: Welcome to Yubi.\nBuyer: Is profit assured?",
            "CSR: We offer guaranteed returns of 14%.",
        ]
    )
    r_str_json = await client.post(
        "/api/v1/evaluations/batch/upload",
        files={"file": ("strings.json", json_str_list.encode("utf-8"), "application/json")},
    )
    assert r_str_json.status_code == 200
    assert r_str_json.json()["succeeded_items"] == 2
    assert r_str_json.json()["results"][1]["compliance_status"] == "NON_COMPLIANT"
