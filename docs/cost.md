# Cost Review & Per-Run Budgets (P4-10)

## Model

Completed runs record `stats.cost_usd = reviews_scored ×
RUN_COST_PER_REVIEW_USD` (default $0.002/review). Operators set the unit
price from their actual compute + embedding/LLM spend; the estimate is
recorded on every completed run for auditability
(`app/services/cost.py`).

## Dashboard

`GET /api/v1/admin/costs` (org admin role required) returns: run count,
total/average estimated USD, the alert threshold, and the outlier list
(runs above `RUN_COST_ALERT_THRESHOLD_USD`, default $10).

## Outlier alert

When a run's estimated cost exceeds the threshold, the executor logs
`run_cost_outlier` at warning level and dispatches a signed
`run.cost_alert` webhook to the org's endpoints — the same delivery path
as `run.completed`. Alert rule for log-based paging:
`docs/runbooks.md` (run failure spike section covers cost outliers).

## Review cadence

Recompute `RUN_COST_PER_REVIEW_USD` monthly from provider invoices
(embedding + LLM + compute per scored review) and record the change in
this file. Plan limits (P3-13) bound daily run counts per org on top of
per-run cost alerts.
