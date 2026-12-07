# Adversarial Robustness Report — deception v1 (P2-14)

Artifact: `backend/artifacts/deception-tfidf-v1.joblib` · Report:
`backend/artifacts/adversarial-v1.json` (regenerate:
`python -m ml.training.adversarial` from `backend/`)

Sample: 200 template-spam + 200 organic reviews from the synthetic
corpus (held-out titles are not separated here — attacks transform the
same texts the metrics below measure).

| Condition | Detection (template) | False positives (organic) |
|---|---|---|
| Original | 1.00 | 0.00 |
| Paraphrase (synonym swaps) | 1.00 | — |
| Translation EN → Hinglish | 1.00 | — |
| Length padding (organic ×3 filler) | — | 0.00 |
| Truncation (template @40%) | 1.00 | — |
| Emoji padding (organic) | — | 0.00 |

## Honest limitations

- The synthetic generator's templates are lexically close to the
  training distribution, so these numbers measure attack *mechanics*
  (the transforms do not break the TF-IDF+LR pipeline), not field
  robustness against motivated human paraphrasers.
- Char_wb n-grams are doing much of the resilience work here; a
  word-only model would degrade faster under paraphrase.
- Re-run against human-labeled attacks (P2-01 pipeline) before any
  external robustness claim. The harness (`ml/training/adversarial.py`)
  is attack-set-agnostic: point it at human-paraphrased texts later.
