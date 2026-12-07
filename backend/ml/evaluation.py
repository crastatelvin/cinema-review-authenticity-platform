"""Evaluation harness (P2-11): one command reproduces all headline metrics.

    python -m ml.evaluation

Evaluates the committed deception + sentiment artifacts on the frozen
golden set (title-held-out test split of the synthetic corpus, seed
42 — same protocol as training, P2-16). Writes
artifacts/benchmark-v1.json and copies it to the frontend public dir
for the /benchmark page.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from app.engine.splits import freeze_golden_set, split_by_title
from ml.training.dataset import load_corpus


def _deception_metrics(predictor, rows) -> dict:
    from ml.training.train import expected_calibration_error

    y_true = [r["label"] for r in rows]
    probs = [predictor(r["text"]) for r in rows]
    from ml.training.train import _metrics as _m

    metrics = _m(y_true, probs, [r.get("language", "en") for r in rows])
    metrics["ece"] = expected_calibration_error(y_true, probs)
    return metrics


def _sentiment_metrics(predictor, rows: list[dict]) -> dict:
    from sklearn.metrics import f1_score

    from ml.training.sentiment import sentiment_labels_from_corpus

    labeled = sentiment_labels_from_corpus(rows)
    y_true = [r["sentiment_label"] for r in labeled]
    y_pred = []
    for row in labeled:
        score = predictor(row["text"])
        y_pred.append("pos" if score >= 0.3 else ("neg" if score <= -0.3 else "neu"))
    per_language = {}
    for lang in sorted({r.get("language", "en") for r in labeled}):
        idx = [i for i, r in enumerate(labeled) if r.get("language", "en") == lang]
        if len(idx) >= 10:
            per_language[lang] = round(
                float(f1_score([y_true[i] for i in idx], [y_pred[i] for i in idx], average="macro", zero_division=0)),
                4,
            )
    return {
        "f1_macro": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "f1_per_language": per_language,
        "n": len(labeled),
    }


def run_evaluation(backend_dir: Path) -> dict:
    from app.engine.deception_predictor import load_predictor
    from app.engine.sentiment_predictor import load_sentiment_predictor

    records = load_corpus(backend_dir / "tests" / "corpus" / "synthetic_india.jsonl")
    _train, _valid, test = split_by_title(records, seed=42)
    _frozen, golden_hash = freeze_golden_set(test)

    deception = load_predictor(str(backend_dir / "artifacts" / "deception-tfidf-v1.joblib"))
    sentiment = load_sentiment_predictor(str(backend_dir / "artifacts" / "sentiment-tfidf-v1.joblib"))
    if deception is None or sentiment is None:
        raise SystemExit("committed artifacts missing — train first (see docs/ml-training.md)")

    raw_rows = [
        json.loads(line)
        for line in (backend_dir / "tests" / "corpus" / "synthetic_india.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    # Sentiment evaluation needs raw corpus rows aligned with the test split titles.
    test_titles = {r["title_key"] for r in test}
    raw_test = [r for r in raw_rows if r.get("title_key") in test_titles]

    report = {
        "golden_set": {"n": len(test), "sha256": golden_hash, "split": "by-title seed=42 (test)"},
        "deception_v1": _deception_metrics(deception, test),
        "sentiment_v1": _sentiment_metrics(sentiment, raw_test),
        "caveat": "Synthetic corpus (generator silver labels). Human-labeled golden set supersedes this benchmark.",
    }
    return report


def main() -> None:
    backend = Path(__file__).resolve().parents[1]
    report = run_evaluation(backend)
    out = backend / "artifacts" / "benchmark-v1.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    frontend_public = backend.parent / "frontend" / "public" / "benchmark"
    frontend_public.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(out, frontend_public / "v1.json")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
