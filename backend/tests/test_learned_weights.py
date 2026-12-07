"""P2-08: learned weights benchmark — parity on synthetic, priors stay."""

import json
from pathlib import Path

from app.engine.scoring import PRIOR_WEIGHTS

BACKEND = Path(__file__).resolve().parents[1]
REPORT = BACKEND / "artifacts" / "weights-learned-v1.json"


def test_learned_weights_report_shape():
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    learned = report["learned_weights"]
    assert set(learned) == {"S1", "S2", "S3", "S4", "S5", "S7"}
    assert all(v >= 0 for v in learned.values())  # constrained non-negative
    assert abs(sum(learned.values()) - 1.0) < 0.01
    assert report["test"]["auc_prior"] >= 0.85
    assert report["test"]["auc_learned"] >= report["test"]["auc_prior"] - 0.02


def test_priors_remain_production_default():
    # Synthetic parity means no justification to displace the priors (P2-08).
    assert PRIOR_WEIGHTS["S1"] == 0.30
    assert PRIOR_WEIGHTS["S4"] == 0.15
