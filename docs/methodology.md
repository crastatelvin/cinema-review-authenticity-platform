# Cineverity Methodology

**Version 1.0** · 2026-12-07 · Cite as: Cineverity Methodology v1.0 (2026-12-07)

## Question

For a film, Cineverity estimates **review-authenticity risk** (0–100):
the likelihood that review activity around the title shows signs of
coordination or manufacture rather than independent opinion. It is a
prioritisation signal with evidence — never a proof about any
individual reviewer, and never a claim that a producer bought reviews.

## Signals

| ID | Signal | Level | What it measures |
|---|---|---|---|
| S1 | Deceptive-review probability | review | Calibrated classifier output |
| S2 | Duplication | review | Exact copies, embedding near-duplicates (cos ≥ 0.92), cross-script (Roman↔Devanagari) canonical matches, MinHash clusters |
| S3 | Template/PR phrases | review | Curated Indian film-PR phrase library (EN/Hinglish/Devanagari), evidence spans |
| S4 | Temporal coordination | platform | Burst z-score, pre-release share, release-relative histogram, hour entropy (Asia/Kolkata), gap regularity |
| S5 | Rating–text mismatch | review | |rating − sentiment| with language-aware sentiment |
| S6 | Rating distribution | platform | Mid/extreme shares vs language×genre cohort baseline |
| S7 | Author concentration | review+platform | Repeat authors; Herfindahl index over author hashes |
| S8 | Cross-platform divergence | platform | Risk distance from other platforms' median (+ permutation p-value, BH-adjusted) |
| S9 | Language-mix anomaly | platform | Jensen–Shannon divergence vs expected language distribution |
| S10 | Verified-ratio anomaly | platform | High ratings concentrated among unverified reviewers |
| S11 | Brigade/competitor targeting | platform | High-rating reviews negatively mentioning rival releases (±60 days) |
| S12 | Coordination graph | platform | Components from rare shared phrases + co-bursting (<10 min, same language) |

## Scoring

Per-review risk is a coverage-aware weighted mean: weights renormalize
over *available* signals only — missing data widens uncertainty, it
never counts as clean. Per-platform risk blends the review mean
(anchor 0.5) with available platform signals under the same rule.
Overall risk weights platforms by review count × source reliability.
Below 30 scored reviews (or <50% coverage) the verdict is
`insufficient_coverage` — no point estimate is published.

Confidence intervals come from an author-cluster bootstrap (1,000
resamples, seeded): reviews are resampled by author, not by row,
because reviews by one author are correlated.

Bands: 0–24 low · 25–44 moderate · 45–64 elevated · 65–100 high.
Weights are versioned (`w-priors-v1`); changes require a benchmark run.

## Calibration & models

- Deception classifier: TF-IDF (word+char) logistic regression,
  temperature-scaled on the validation split (P2-04). Held-out
  metrics and the reliability curve are published on `/benchmark`
  and in `docs/model-cards/`.
- Sentiment: TF-IDF 3-class model (P2-05), lexicon fallback.
- **Training-data caveat (v1.0):** models above are trained on the
  synthetic corpus (generator silver labels). Human-labeled training
  (annotation pipeline, P2-01) supersedes them; treat v1 metrics as
  pipeline validation, not field accuracy.

## Coverage & honesty rules

- Every score ships with coverage: requested/succeeded/failed/skipped
  sources, quarantine counts, and the list of unavailable signals.
- A blocked source (403/challenge) shows as `blocked`; partner-gated
  sources show as `not_authorized`. Gaps are displayed, never filled
  with another source's numbers.
- Every run stores a reproducibility manifest: code version, model
  versions, weights version, seed, config hash, baseline versions,
  source policies and fetch timestamps.
- Published findings carry a corrections path (right of reply,
  versioned reports — see IMPLEMENTATION_PLAN §14.2).

## Limitations

- Indian platform coverage is partial by necessity: BookMyShow and
  IMDb are partner/corpus-gated; scores rest on accessible sources.
- Hinglish/code-mixed NLP is heuristic-grade in v1 (script-aware
  rules); Indic statistical language ID is on the roadmap.
- Coordination signals can false-positive on genuine fan enthusiasm
  (release-day bursts, template-like praise). That is why outputs are
  risk bands with evidence, not verdicts.

## Changelog

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | First published methodology: S1–S12, coverage-aware aggregation, cluster-bootstrap CIs, synthetic-trained v1 models with caveats |
