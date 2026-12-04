"""Empirical evaluation of precision, recall, FPR, and FNR on the labeled synthetic gold dataset."""

import json
from pathlib import Path

import pytest


@pytest.mark.asyncio
async def test_gold_labeled_dataset_accuracy_metrics(pipeline):
    dataset_path = Path(__file__).resolve().parent.parent / "sample_data" / "gold_labeled_dataset.json"
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))

    tp = fp = tn = fn = 0
    policy_hits = 0
    policy_expected_total = 0

    for row in dataset:
        res = await pipeline.evaluate_single(row["payload"])
        predicted_flagged = res.evaluation.compliance_status != "COMPLIANT"
        expected_flagged = bool(row["expected_flagged"])

        if expected_flagged and predicted_flagged:
            tp += 1
        elif not expected_flagged and predicted_flagged:
            fp += 1
        elif not expected_flagged and not predicted_flagged:
            tn += 1
        elif expected_flagged and not predicted_flagged:
            fn += 1

        expected_pols = set(row["expected_policies"])
        actual_pols = {v.policy_id for v in res.evaluation.violations}
        policy_expected_total += len(expected_pols)
        policy_hits += len(expected_pols & actual_pols)

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    fnr = fn / (fn + tp) if (fn + tp) else 0.0

    print(
        f"\n[GOLD DATASET METRICS] n={len(dataset)} TP={tp} FP={fp} TN={tn} FN={fn} | "
        f"Precision={precision:.4f} Recall={recall:.4f} FPR={fpr:.4f} FNR={fnr:.4f} | "
        f"PolicyRecall={policy_hits}/{policy_expected_total}"
    )

    assert precision >= 0.90
    assert recall >= 0.80
    assert fpr <= 0.10
    assert fnr <= 0.20
