# Observability (P4-03)

## Signals

- **Logs**: structured (structlog) JSON via `configure_logging()`; run
  pipeline logs keyed by `run_id` (`run_failed`, `run_cancelled`,
  `monitor_alert_failed`, vendor-browser fetch audit). Startup warnings
  list disabled sources (`validate_startup_config`).
- **Metrics**: Prometheus at authenticated `GET /metrics`
  (`prometheus-fastapi-instrumentator` HTTP metrics +
  `cineverity_run_terminal_total{outcome}` / `cineverity_run_reviews`
  from `app/core/metrics.py`, incremented at run completion/failure in
  `run_execution.py`).
- **Traces/errors**: Sentry via `SENTRY_DSN` + `SENTRY_TRACES_SAMPLE_RATE`
  (no-op when unset). FastAPI integration is automatic via the SDK.
- **Health**: `GET /health` returns 200 only when the DB answers
  `SELECT 1`; otherwise 503 degraded. `GET /api/v1/status` is the public
  status summary rendered by the `/status` page.
- **Dashboards**: `ops/grafana/cineverity-dashboard.json` (HTTP 5xx, p95
  latency, run outcomes, reviews/run).
- **Alerts**: `ops/prometheus/alert-rules.yml` — API 5xx >5% (page),
  read p95 >300ms / write p95 >500ms (SLO §16.1), scrape target down
  (page), run failure spike >25% (ticket).

## SLOs watched

Read API p95 < 300ms, write p95 < 500ms (§16.1), measured by load test
(P4-02) and the latency alerts above. Run completion/failure ratio and
coverage states are visible on the status page and in run stats.

## On-call

Runbooks: `docs/runbooks.md`. Incident comms template:
`docs/status-incident-template.md`.
