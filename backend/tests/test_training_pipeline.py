"""P2-02: training pipeline — splits, metrics, manifest, determinism."""

import json

import joblib

from ml.training.dataset import load_annotations, load_corpus
from ml.training.train import save_artifact, train_and_evaluate

ORGANIC = [
    "the quiet drama unfolds slowly but the performances carry it beautifully home",
    "I loved the restrained direction and the honest writing throughout",
    "A patient film with excellent sound design and no wasted scenes at all",
    "the story meanders in the middle yet the climax lands with real force",
]
DECEPTIVE = [
    "blockbuster of the year must watch full paisa vasool dhamaka experience guaranteed",
    "best film of the decade career best performance book your tickets now immediately",
    "ekdum mast picture hai blockbuster hai zaroor dekho family ke saath",
    "boring waste awful bakwas bekar faltu time waste complete disaster film",
]


def _records(n_titles=20):
    records = []
    for t in range(n_titles):
        for i in range(6):
            records.append({"text": ORGANIC[i % 4] + f" part {t}-{i}", "label": 0, "source_label": "organic", "title_key": f"film{t}", "language": "en", "rating": 7.0, "posted_offset_hours": float(i)})
            records.append({"text": DECEPTIVE[i % 4] + f" part {t}-{i}", "label": 1, "source_label": "template_spam", "title_key": f"film{t}", "language": "hinglish", "rating": 10.0, "posted_offset_hours": float(i)})
    return records


def test_train_evaluate_and_save(tmp_path):
    result = train_and_evaluate(_records(), config={"seed": 7})
    assert result["splits"]["train"] > 0 and result["splits"]["test"] > 0
    assert result["metrics"]["test"]["auc"] >= 0.9
    assert "ece" in result["metrics"]["test"]
    assert len(result["config_hash"]) == 64
    assert len(result["data_hash"]) == 64

    manifest = save_artifact(result, tmp_path / "model.joblib")
    assert manifest["artifact_sha256"]
    assert manifest["metrics"]["test"]["auc"] == result["metrics"]["test"]["auc"]
    bundle = joblib.load(tmp_path / "model.joblib")
    prob = bundle["pipeline"].predict_proba(["blockbuster of the year must watch paisa vasool"])[0][1]
    assert prob > 0.5


def test_training_is_deterministic():
    records = _records()
    first = train_and_evaluate(records, config={"seed": 3})
    second = train_and_evaluate(records, config={"seed": 3})
    assert first["metrics"] == second["metrics"]
    assert first["config_hash"] == second["config_hash"]


def test_load_annotations_drops_uncertain():
    rows = [
        {"text": "good one", "label": "organic", "title_key": "f1"},
        {"text": "spammy one", "label": "deceptive", "title_key": "f1"},
        {"text": "unsure one", "label": "uncertain", "title_key": "f1"},
    ]
    mapped = load_annotations(rows)
    assert [r["label"] for r in mapped] == [0, 1]


def test_load_corpus_maps_labels(tmp_path):
    path = tmp_path / "c.jsonl"
    path.write_text(
        "\n".join(
            json.dumps({"text": "x text here", "label": label, "title_key": "f1", "language": "en", "rating": 8.0, "posted_offset_hours": 1.0})
            for label in ["organic", "template_spam", "pre_release_burst"]
        ),
        encoding="utf-8",
    )
    rows = load_corpus(path)
    assert [r["label"] for r in rows] == [0, 1, 0]
