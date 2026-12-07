# Model Card — cineverity-deception v1

- **Task:** deceptive-review probability (S1) for film reviews (EN + Hinglish/roman + Devanagari text via TF-IDF features)
- **Artifact:** `backend/artifacts/deception-tfidf-v1.joblib` (sha256 `470dd5ca53374e1e…`)
- **Config hash:** `f7bbdecc7cecf25c…` · **Data hash:** `92e3ef2d6fa79373…`
- **Temperature (P2-04):** 0.05 (fitted on validation split; synthetic separability drives it to the 0.05 bound)

## Metrics (split-by-title held-out)

| Split | AUC | PR-AUC | Precision | Recall | F1 | ECE (raw) | ECE (calibrated) |
|---|---|---|---|---|---|---|---|
| valid | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.0634 | — |
| test | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.064 | 0.0 |

Per-language AUC (test): {'en': 1.0, 'hinglish': 1.0}

## Reliability curve (test split, calibrated)

| Bin | Count | Mean predicted | Observed freq |
|---|---|---|---|
| 0 | 218 | 0.0 | 0.0 |
| 1 | 0 | None | None |
| 2 | 0 | None | None |
| 3 | 0 | None | None |
| 4 | 0 | None | None |
| 5 | 0 | None | None |
| 6 | 0 | None | None |
| 7 | 0 | None | None |
| 8 | 0 | None | None |
| 9 | 148 | 1.0 | 1.0 |

## Limitations

- Trained on the **synthetic** corpus (generator silver labels, seed 42).
  Perfect separation reflects templated generator text, not field
  performance. Retraining on human annotations (P2-01 pipeline) is
  required before any external accuracy claim.
- Recommendation/sarcasm edge cases are covered by traps fixtures, not
  by training distribution.
- ONNX export blocked by skl2onnx char_wb limitation (see
  docs/ml-training.md); joblib is the production format.

## Approval

Register via `scripts/register_deception_v1.py`; approval recorded in
the model registry with approver identity (P2-12/P2-18).
