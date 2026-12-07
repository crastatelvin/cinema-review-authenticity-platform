# ML Training Protocol

Companion to `backend/app/engine/splits.py` (P2-16) and the pipeline in
`backend/ml/training/`.

## Data

- **Synthetic corpus** (`tests/corpus/synthetic_india.jsonl`, 2,000 rows,
  seed 42): generator labels are silver labels for pipeline development.
- **Human annotations** (P2-01): `annotations` table via
  `POST /api/v1/annotations`. Training on human labels supersedes
  synthetic training; synthetic is the smoke-test corpus.
- Licence register per dataset: `docs/ml-licences.md` (P2-17).

## Splits (leakage controls)

- Split **by title** (group-disjoint train/valid/test) — never by row.
- Temporal split available for time-feature evaluation
  (`posted_offset_hours`).
- Golden sets are frozen by sha256 content hash
  (`freeze_golden_set`); a changed hash means a new dataset version.

## Training

`python -m ml.training.train --corpus <jsonl> --out <artifact.joblib>`

- Backend `tfidf-lr` (default): word+char TF-IDF union → balanced
  logistic regression. CPU-only, deterministic with fixed seed.
- A transformer backend (DistilBERT fine-tune) is the documented
  upgrade once human labels are sufficient; it plugs into the same
  artifact bundle format.
- Every run writes a manifest: config (+ hash), data hash, split
  sizes, valid/test metrics, artifact sha256, temperature.

## ONNX export (P2-03 note)

The v1 production artifact is the joblib bundle (sklearn is already a
runtime dependency via sentence-transformers). ONNX export via
skl2onnx is blocked for the union pipeline: skl2onnx converts only
`tokenizer='word'` TF-IDF vectorizers — the `char_wb` branch raises
`NotImplementedError`. A word-only export variant can be produced from
the same pipeline steps if an ONNX-only runtime is ever adopted; until
then joblib is the supported format and the limitation is recorded
here rather than silently degrading the model.

## Calibration & registry

- Temperature scaling fitted on the valid split (P2-04); ECE gates
  promotion (target ≤ 0.08 on the held-out test split).
- Artifacts are registered as **candidates**; only `approved` versions
  are pinned to runs (P2-12). Approval requires a model card and
  recorded metrics (P2-18).
