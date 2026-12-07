"""P2-11: benchmark harness reproduces metrics; golden set frozen by hash."""

import json
from pathlib import Path

from ml.evaluation import run_evaluation

BACKEND = Path(__file__).resolve().parents[1]


def test_benchmark_report_gates():
    report = json.loads((BACKEND / "artifacts" / "benchmark-v1.json").read_text(encoding="utf-8"))
    assert report["deception_v1"]["auc"] >= 0.85
    assert report["deception_v1"]["ece"] <= 0.08
    assert report["sentiment_v1"]["f1_macro"] >= 0.80
    assert len(report["golden_set"]["sha256"]) == 64
    assert report["golden_set"]["n"] > 300


def test_evaluation_reproduces_committed_numbers():
    committed = json.loads((BACKEND / "artifacts" / "benchmark-v1.json").read_text(encoding="utf-8"))
    fresh = run_evaluation(BACKEND)
    assert fresh["golden_set"]["sha256"] == committed["golden_set"]["sha256"]
    assert fresh["deception_v1"]["auc"] == committed["deception_v1"]["auc"]
    assert fresh["sentiment_v1"]["f1_macro"] == committed["sentiment_v1"]["f1_macro"]
