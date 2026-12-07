"""P2-14: adversarial report exists with per-attack numbers; transforms work."""

import json
from pathlib import Path

from ml.training.adversarial import emoji_pad, evaluate, paraphrase, translate_to_hinglish, truncate

BACKEND = Path(__file__).resolve().parents[1]
REPORT = BACKEND / "artifacts" / "adversarial-v1.json"


def test_report_covers_every_attack():
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    assert report["original"]["detection_rate"] >= 0.9
    for attack in (
        "paraphrase",
        "translation_en_to_hinglish",
        "length_padding_organic",
        "length_truncation_template",
        "emoji_padding_organic",
    ):
        assert attack in report["attacks"], attack


def test_transforms_actually_transform():
    text = "Blockbuster of the year, must watch guaranteed"
    assert paraphrase(text) != text.lower()
    assert "zaroor dekho" in translate_to_hinglish(text)
    assert len(truncate(text, 0.4)) < len(text)
    assert emoji_pad(text).endswith("💯")


def test_evaluate_shape_on_tiny_sample():
    def fake_predictor(t):
        return 0.9 if "spammy" in t else 0.1

    report = evaluate(fake_predictor, ["a spammy template text here"], ["a calm organic take here"])
    assert report["original"]["detection_rate"] == 1.0
    assert report["original"]["false_positive_rate"] == 0.0
