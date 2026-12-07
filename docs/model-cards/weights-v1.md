# Aggregation Weights Benchmark (P2-08)

Learned weights fitted by constrained (non-negative) logistic
regression on review-level signals S1–S5/S7 vs the hand-set priors in
`engine/scoring.py` (`w-priors-v1`). Full report:
`backend/artifacts/weights-learned-v1.json`.

## Held-out results (split-by-title, synthetic corpus)

| Weights | AUC (test, n=366) |
|---|---|
| Priors (`w-priors-v1`) | 1.0 |
| Learned (`learned-v1`) | 1.0 |

## Learned weights

| Signal | Prior | Learned |
|---|---|---|
| S1 deception | 0.30 | 0.4529 |
| S2 duplicates | 0.15 | 0.2783 |
| S3 templates | 0.10 | 0.1966 |
| S4 temporal | 0.15 | 0.0 |
| S5 mismatch | 0.10 | 0.0705 |
| S7 author | 0.07 | 0.0017 |

## Decision

**No measurable improvement on synthetic data** (both perfect — the
generator distribution is separable by construction). The learned set
also zeroes S4, which reflects the corpus (pre-release rows are
organic-labeled) rather than field value. Production therefore keeps
the linear prior baseline; learned weights become candidates only
after a human-labeled benchmark (P2-01 pipeline) shows a real delta.
Re-run `python -m ml.training.weights` after human labels land.
