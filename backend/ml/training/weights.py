"""Learned aggregation weights (P2-08).

Constrained logistic regression (non-negative coefficients, projected)
mapping review-level signals to the deceptive label, trained on the
synthetic corpus with split-by-title evaluation against the hand-set
priors in engine.scoring. The linear prior baseline stays the
production default until a learned set demonstrably beats it on
human-labeled data.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.engine.scoring import PRIOR_WEIGHTS, score_review
from app.engine.splits import split_by_title

REVIEW_SIGNALS = ("S1", "S2", "S3", "S4", "S5", "S7")


def _features(rows: list[dict]) -> tuple[list[list[float]], list[int]]:
    X, y = [], []
    for row in rows:
        signals = row.get("signals") or {}
        X.append([float(signals.get(code) or 0.0) for code in REVIEW_SIGNALS])
        y.append(int(row["label"]))
    return X, y


def fit_constrained_weights(X, y) -> dict[str, float]:
    """Logistic regression with non-negativity projection (constrained)."""
    from sklearn.linear_model import LogisticRegression

    clf = LogisticRegression(max_iter=1000, solver="lbfgs")
    clf.fit(X, y)
    coefficients = [max(0.0, float(c)) for c in clf.coef_[0]]
    total = sum(coefficients)
    if total <= 0:
        return dict(PRIOR_WEIGHTS)
    normalized = {code: round(c / total, 4) for code, c in zip(REVIEW_SIGNALS, coefficients)}
    return normalized


def _auc(y_true, scores) -> float:
    from sklearn.metrics import roc_auc_score

    if len(set(y_true)) < 2:
        return 0.5
    return round(float(roc_auc_score(y_true, scores)), 4)


def benchmark_weights(records: list[dict], seed: int = 42) -> dict:
    """Compare learned vs prior weights on the title-held-out test split."""
    train, _valid, test = split_by_title(records, seed=seed)
    X_train, y_train = _features(train)
    learned = fit_constrained_weights(X_train, y_train)

    def prior_scores(split):
        return [score_review(r.get("signals") or {}).risk_raw or 0.0 for r in split]

    def learned_scores(split):
        out = []
        for r in split:
            values = r.get("signals") or {}
            total_w = sum(learned.get(c, 0.0) for c in REVIEW_SIGNALS if values.get(c) is not None)
            if total_w <= 0:
                out.append(0.0)
                continue
            out.append(sum(learned.get(c, 0.0) * float(values.get(c)) for c in REVIEW_SIGNALS if values.get(c) is not None) / total_w)
        return out

    y_test = [r["label"] for r in test]
    return {
        "prior_weights": PRIOR_WEIGHTS,
        "learned_weights": learned,
        "test": {
            "n": len(test),
            "auc_prior": _auc(y_test, prior_scores(test)),
            "auc_learned": _auc(y_test, learned_scores(test)),
        },
        "seed": seed,
    }


def corpus_records_with_signals(corpus_path: str | Path) -> list[dict]:
    """Corpus rows enriched with production signal values."""
    from app.engine.deception_predictor import load_predictor
    from app.engine.signals import compute_signals
    from ml.training.dataset import load_corpus

    records = load_corpus(corpus_path)
    backend = Path(__file__).resolve().parents[2]
    predictor = load_predictor(str(backend / "artifacts" / "deception-tfidf-v1.joblib"))
    rows = [
        {
            "platform": "tmdb",
            "text": r["text"],
            "rating": r.get("rating"),
            "rating_scale": "10",
            "author_hash": f"author-{i % 400}",
            "language": r.get("language", "en"),
            "script": "latin",
            "posted_at": None,
            "timestamp_precision": "approximate",
            "source_url": "https://example.com/corpus",
            "verified": None,
        }
        for i, r in enumerate(records)
    ]
    results = compute_signals(rows, deception_predictor=predictor)
    for record, (signals, _flags) in zip(records, results):
        record["signals"] = {s.signal: s.value for s in signals}
    return records


def main() -> None:
    backend = Path(__file__).resolve().parents[2]
    records = corpus_records_with_signals(backend / "tests" / "corpus" / "synthetic_india.jsonl")
    report = benchmark_weights(records)
    out = backend / "artifacts" / "weights-learned-v1.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report["test"], indent=2))
    print("learned:", report["learned_weights"])


if __name__ == "__main__":
    main()
