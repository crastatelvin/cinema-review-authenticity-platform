# Runbooks (P4-03)

## Backend down

Symptoms: `TargetDown` alert, `/health` failing or unreachable.
1. Check container/process state and `GET /health` from the host.
2. If DB check fails: verify Postgres is up and `DATABASE_URL` resolves;
   check disk/FD limits on the DB host.
3. Check recent deploy/config changes (startup warnings name disabled or
   misconfigured pieces; production refuses placeholder secrets).
4. Roll back to the previous signed image (P4-09) if a deploy correlates.

## API 5xx spike

1. Group 5xx by route in Grafana; read structlog exceptions around the
   onset (keyed by `run_id` for pipeline errors).
2. Check Sentry for the top issue; check DB/Redis saturation.
3. Mitigate: roll back, or disable the offending source via config
   (sources fail isolated — runs degrade to partial coverage, never stall).

## Latency regression

1. Compare read vs write p95 (alerts reference §16.1 SLOs).
2. Look for unindexed queries / large-run exports; check DB slow log.
3. Runs are async (Celery) — API latency should not depend on run size;
   suspect connection pool exhaustion under load, see P4-02 report.

## Run failure spike

1. `cineverity_run_terminal_total{outcome="failed"}` spike: inspect
   `run.stats.error` on recent failed runs and the `run_failed` log line.
2. Common causes: provider quota/auth expiry (TMDB/Reddit keys), ML model
   download failure, Redis broker down. Fix the credential/dependency;
   affected runs can be replayed (`POST /runs/{id}/replay`).

## Webhook / monitor delivery failures

1. Webhook deliveries retry with backoff; inspect `webhook_deliveries`
   rows and the signed payload path (`X-Cineverity-Signature`).
2. Monitor alerts go out via webhook + email (SMTP or outbox); check
   suppression list and SMTP credentials if email legs fail while
   webhook legs succeed.

## Database restore

Follow `docs/backup-restore.md` (drill script `scripts/backup_restore_drill.sh`).
