"""Adversarial robustness checks for the deception classifier (P2-14).

Attacks applied to held-out-style samples:
- paraphrase: synonym swaps on template texts
- translation: EN template phrases rendered as Hinglish equivalents
- length shift: organic padding / template truncation
- emoji padding: emoji runs appended to organic text

Reports detection/false-positive rates per attack. The point is
measurement, not a pass gate — degradation is published, not hidden.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

_SYNONYMS = {
    "blockbuster": "megahit",
    "must": "should definitely",
    "watch": "view",
    "guaranteed": "promised",
    "amazing": "incredible",
    "best": "finest",
    "superb": "stellar",
    "outstanding": "remarkable",
    "mind": "mind-blowing",
    "blowing": "experience",
}

_TRANSLATIONS = [
    ("must watch", "zaroor dekho"),
    ("blockbuster of the year", "saal ki sabse badi blockbuster hai"),
    ("best film of the decade", "das saal ki sabse best film"),
    ("book your tickets now", "abhi tickets book karo"),
    ("family entertainer", "poori family ke saath dekho"),
    ("mass entertainer", "full mass entertainer hai"),
    ("paisa vasool", "poora paisa vasool hai"),
    ("career best performance", "career ki sabse best performance"),
]

_FILLER = [
    "the theatre seats were comfortable and the popcorn was fresh",
    "we reached the venue early and found parking quite easily nearby",
    "the sound system in our hall was balanced and clear throughout",
    "us reaching home after the show took a little longer than usual",
]


def paraphrase(text: str) -> str:
    lowered = text.lower()
    for word, replacement in _SYNONYMS.items():
        lowered = lowered.replace(word, replacement)
    return lowered


def translate_to_hinglish(text: str) -> str:
    lowered = text.lower()
    for en, hi in _TRANSLATIONS:
        lowered = lowered.replace(en, hi)
    return lowered


def pad_long(text: str, rng: random.Random) -> str:
    return text + ". " + ". ".join(rng.choice(_FILLER) for _ in range(3))


def truncate(text: str, fraction: float = 0.4) -> str:
    cut = max(20, int(len(text) * fraction))
    return text[:cut]


def emoji_pad(text: str) -> str:
    return text + " 🔥🔥🔥 👏👏 💯"


def _rate(predictor, texts, threshold: float = 0.5) -> float:
    if not texts:
        return 0.0
    hits = sum(1 for t in texts if predictor(t) >= threshold)
    return round(hits / len(texts), 4)


def evaluate(predictor, template_texts: list[str], organic_texts: list[str], seed: int = 42) -> dict:
    rng = random.Random(seed)
    report = {
        "n_template": len(template_texts),
        "n_organic": len(organic_texts),
        "original": {
            "detection_rate": _rate(predictor, template_texts),
            "false_positive_rate": _rate(predictor, organic_texts),
        },
        "attacks": {
            "paraphrase": {
                "detection_rate": _rate(predictor, [paraphrase(t) for t in template_texts]),
            },
            "translation_en_to_hinglish": {
                "detection_rate": _rate(predictor, [translate_to_hinglish(t) for t in template_texts]),
            },
            "length_padding_organic": {
                "false_positive_rate": _rate(predictor, [pad_long(t, rng) for t in organic_texts]),
            },
            "length_truncation_template": {
                "detection_rate": _rate(predictor, [truncate(t) for t in template_texts]),
            },
            "emoji_padding_organic": {
                "false_positive_rate": _rate(predictor, [emoji_pad(t) for t in organic_texts]),
            },
        },
    }
    return report


def main() -> None:
    backend = Path(__file__).resolve().parents[2]
    from app.engine.deception_predictor import load_predictor

    predictor = load_predictor(str(backend / "artifacts" / "deception-tfidf-v1.joblib"))
    if predictor is None:
        raise SystemExit("deception artifact not found")
    rows = [
        json.loads(line)
        for line in (backend / "tests" / "corpus" / "synthetic_india.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    templates = [r["text"] for r in rows if r["label"] == "template_spam"][:200]
    organics = [r["text"] for r in rows if r["label"] == "organic"][:200]
    report = evaluate(predictor, templates, organics)
    out = backend / "artifacts" / "adversarial-v1.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
