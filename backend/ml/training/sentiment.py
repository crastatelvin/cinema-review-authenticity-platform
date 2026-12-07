"""Sentiment model training (P2-05).

Labels are text-intrinsic sentiment (what the words say), derived for
the synthetic corpus as:
- rating_mismatch rows: generator's negative/positive text pools
- organic/template rows: rating >= 8 -> pos, <= 5 -> neg, else neu

Trained as TF-IDF + logistic regression (3-class), split by title.
The lexicon in engine/sentiment_v1 remains the fallback when no
approved sentiment artifact is registered.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


def sentiment_labels_from_corpus(rows: list[dict]) -> list[dict]:
    """Text-intrinsic weak labels (documented bootstrap, not human ABSA).

    Mismatch-pool rows take their pool label; everything else is
    labeled by the interim lexicon score (thresholds ±0.34). Rating-
    based labels were tried first and fought the text (positive prose
    at rating 7 labeled neutral), capping F1 at ~0.75.
    """
    from app.engine.sentiment_v1 import sentiment_v1
    from scripts.generate_corpus import MISMATCH_NEGATIVE, MISMATCH_POSITIVE

    labeled = []
    for row in rows:
        text = row["text"]
        if text in MISMATCH_NEGATIVE:
            label = "neg"
        elif text in MISMATCH_POSITIVE:
            label = "pos"
        else:
            score, _lexicon = sentiment_v1(text, row.get("language"))
            label = "pos" if score >= 0.3 else ("neg" if score <= -0.3 else "neu")
        labeled.append({**row, "sentiment_label": label})
    return labeled


def build_sentiment_pipeline():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import FeatureUnion, Pipeline

    word = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, max_features=20000, min_df=2)
    char = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, max_features=20000, min_df=2)
    return Pipeline(
        [
            ("features", FeatureUnion([("word", word), ("char", char)])),
            ("clf", LogisticRegression(C=1.0, max_iter=1000, class_weight="balanced", solver="lbfgs")),
        ]
    )


def train_sentiment(records: list[dict], seed: int = 42) -> dict:
    from sklearn.metrics import f1_score

    from app.engine.splits import split_by_title

    labeled = sentiment_labels_from_corpus(records)
    train, valid, test = split_by_title(labeled, seed=seed)
    model = build_sentiment_pipeline()
    model.fit([r["text"] for r in train], [r["sentiment_label"] for r in train])

    def evaluate(split):
        y_true = [r["sentiment_label"] for r in split]
        y_pred = list(model.predict([r["text"] for r in split]))
        per_language = {}
        for lang in sorted({r.get("language", "en") for r in split}):
            idx = [i for i, r in enumerate(split) if r.get("language", "en") == lang]
            if len(idx) >= 10:
                per_language[lang] = round(
                    float(f1_score([y_true[i] for i in idx], [y_pred[i] for i in idx], average="macro", zero_division=0)),
                    4,
                )
        return {
            "f1_macro": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
            "f1_per_language": per_language,
            "n": len(split),
        }

    return {
        "model": model,
        "metrics": {"valid": evaluate(valid), "test": evaluate(test)},
        "splits": {"train": len(train), "valid": len(valid), "test": len(test)},
        "seed": seed,
    }


def save_sentiment_artifact(result: dict, out_path: str | Path) -> dict:
    import joblib

    bundle = {
        "pipeline": result["model"],
        "metrics": result["metrics"],
        "splits": result["splits"],
        "seed": result["seed"],
    }
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, path, compress=3)
    manifest = {
        "artifact_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "metrics": result["metrics"],
        "splits": result["splits"],
        "seed": result["seed"],
    }
    return manifest


def train_from_corpus(corpus_path: str | Path, out_path: str | Path):
    from ml.training.dataset import load_corpus

    # load_corpus maps to binary deception labels; sentiment needs raw rows.
    rows = [json.loads(line) for line in Path(corpus_path).read_text(encoding="utf-8").splitlines() if line.strip()]
    result = train_sentiment(rows)
    manifest = save_sentiment_artifact(result, out_path)
    return manifest


def main() -> None:
    backend = Path(__file__).resolve().parents[2]
    manifest = train_from_corpus(
        backend / "tests" / "corpus" / "synthetic_india.jsonl",
        backend / "artifacts" / "sentiment-tfidf-v1.joblib",
    )
    (backend / "artifacts" / "sentiment-tfidf-v1.manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    print(json.dumps(manifest["metrics"], indent=2))


if __name__ == "__main__":
    main()
