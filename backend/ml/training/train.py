"""Training pipeline (P2-02): split-by-title training with config capture.

Backends:
- ``tfidf-lr`` (default): TF-IDF (word 1-2g + char_wb 3-5g union) +
  logistic regression. Fast, CPU-only, deterministic — the v1
  production candidate.
- ``transformer``: DistilBERT fine-tune via HF Trainer (optional,
  heavy; used once enough human labels exist — see P2-01 caveat).

Every run writes: artifact (joblib bundle), metrics on valid/test,
and a manifest with the exact config (hashed), data hash and seed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from app.engine.splits import freeze_golden_set, split_by_title


def build_pipeline(backend: str = "tfidf-lr"):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import FeatureUnion, Pipeline

    if backend != "tfidf-lr":
        raise ValueError(f"unknown backend {backend!r}; expected 'tfidf-lr' (transformer is P2 follow-up)")
    word = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, max_features=20000, min_df=2)
    char = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, max_features=20000, min_df=2)
    features = FeatureUnion([("word", word), ("char", char)])
    classifier = LogisticRegression(C=1.0, max_iter=1000, class_weight="balanced", solver="lbfgs")
    return Pipeline([("features", features), ("clf", classifier)])


def _config_hash(config: dict) -> str:
    return hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()


def _metrics(y_true, y_prob, languages) -> dict:
    from sklearn.metrics import average_precision_score, f1_score, precision_score, recall_score, roc_auc_score

    y_pred = [1 if p >= 0.5 else 0 for p in y_prob]
    metrics = {
        "auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "n": len(y_true),
    }
    per_language = {}
    for lang in sorted(set(languages)):
        idx = [i for i, l in enumerate(languages) if l == lang]
        if len({y_true[i] for i in idx}) == 2 and len(idx) >= 10:
            per_language[lang] = round(
                float(roc_auc_score([y_true[i] for i in idx], [y_prob[i] for i in idx])), 4
            )
    metrics["auc_per_language"] = per_language
    return metrics


def expected_calibration_error(y_true, y_prob, bins: int = 10) -> float:
    ece = 0.0
    n = len(y_true)
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [i for i, p in enumerate(y_prob) if lo <= p < hi or (b == bins - 1 and p == hi)]
        if not idx:
            continue
        acc = sum(y_true[i] for i in idx) / len(idx)
        conf = sum(y_prob[i] for i in idx) / len(idx)
        ece += (len(idx) / n) * abs(acc - conf)
    return round(ece, 4)


def train_and_evaluate(records: list[dict], config: dict | None = None) -> dict:
    """Train on title-disjoint splits; return artifact-ready result dict."""
    config = {
        "backend": "tfidf-lr",
        "seed": 42,
        "train_ratio": 0.7,
        "valid_ratio": 0.15,
        "model": "tfidf(lr C=1.0, balanced)",
        **(config or {}),
    }
    train, valid, test = split_by_title(
        records, seed=config["seed"], train_ratio=config["train_ratio"], valid_ratio=config["valid_ratio"]
    )
    model = build_pipeline(config["backend"])
    model.fit([r["text"] for r in train], [r["label"] for r in train])

    def evaluate(split):
        probs = model.predict_proba([r["text"] for r in split])[:, 1]
        m = _metrics([r["label"] for r in split], list(probs), [r.get("language", "en") for r in split])
        m["ece"] = expected_calibration_error([r["label"] for r in split], list(probs))
        return m

    # Temperature calibration on the valid split (P2-04).
    from ml.training.calibrate import apply_temperature, fit_temperature, reliability_bins

    valid_probs = list(model.predict_proba([r["text"] for r in valid])[:, 1])
    temperature = fit_temperature([r["label"] for r in valid], valid_probs)
    test_probs = list(model.predict_proba([r["text"] for r in test])[:, 1])
    test_labels = [r["label"] for r in test]
    calibrated = [apply_temperature(p, temperature) for p in test_probs]
    test_metrics = evaluate(test)
    test_metrics["ece_calibrated"] = expected_calibration_error(test_labels, calibrated)
    test_metrics["reliability"] = reliability_bins(test_labels, calibrated)

    _frozen, data_hash = freeze_golden_set(records)
    return {
        "model": model,
        "config": config,
        "config_hash": _config_hash(config),
        "data_hash": data_hash,
        "temperature": temperature,
        "splits": {"train": len(train), "valid": len(valid), "test": len(test)},
        "metrics": {"valid": evaluate(valid), "test": test_metrics},
    }


def save_artifact(result: dict, out_path: str | Path, temperature: float | None = None) -> dict:
    import joblib

    if temperature is None:
        temperature = result.get("temperature", 1.0)
    bundle = {
        "pipeline": result["model"],
        "temperature": temperature,
        "config_hash": result["config_hash"],
        "data_hash": result["data_hash"],
        "metrics": result["metrics"],
        "splits": result["splits"],
    }
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, path, compress=3)
    artifact_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = {
        "config": result["config"],
        "config_hash": result["config_hash"],
        "data_hash": result["data_hash"],
        "artifact_sha256": artifact_hash,
        "splits": result["splits"],
        "metrics": result["metrics"],
        "temperature": temperature,
    }
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the deception classifier (P2-02).")
    parser.add_argument("--corpus", default="tests/corpus/synthetic_india.jsonl")
    parser.add_argument("--out", default="artifacts/deception-tfidf-v1.joblib")
    parser.add_argument("--manifest", default="artifacts/deception-tfidf-v1.manifest.json")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    from ml.training.dataset import load_corpus

    records = load_corpus(args.corpus)
    result = train_and_evaluate(records, config={"seed": args.seed})
    manifest = save_artifact(result, args.out)
    Path(args.manifest).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"metrics": manifest["metrics"], "splits": manifest["splits"]}, indent=2))


if __name__ == "__main__":
    main()
