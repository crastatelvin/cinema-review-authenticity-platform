# Load Test Report (P4-02) — vs §16.1 SLOs

Date: 2026-12-08 · Harness: `scripts/load_test.py`
(50 concurrent clients × 20 requests = 1,000 requests; mixed
status/health/runs-list reads + run-creation writes; 3-hit untimed warmup).

## Environment (caveats first)

Single 6-core shared host; uvicorn ×4 workers; Postgres/Redis via Kiri
emulation; load generator on the same host; another project's pytest
suite was concurrently consuming ~170% CPU during the final runs.
Absolute numbers are therefore a *lower bound* for a dedicated host —
treat borderline classes accordingly.

## Final measured run (2026-12-08)

| Class | n | p50 | p95 | p99 | SLO p95 | Verdict |
|---|---|---|---|---|---|---|
| read:health | 250 | 67 ms | 296 ms | 391 ms | 300 ms | meets |
| read:runs | 250 | 84 ms | 314 ms | 356 ms | 300 ms | misses by ~5% on this host |
| read:status | 250 | 88 ms | 395 ms | 520 ms | 300 ms | misses on this host |
| write (create run) | 250 | 145 ms | 389 ms | 503 ms | 500 ms | meets |

All 1,000 requests succeeded (200/201). Earlier iterations on quieter
moments measured reads p95 52–69 ms and writes p95 65 ms; variance is
host-driven (see caveats).

## Bugs found & fixed by this load test

1. **Celery inspect deadlock**: concurrent `control.inspect().ping()`
   calls in the public status endpoint deadlocked (shared reply queue),
   leaking threadpool threads until the API stalled completely
   (every request timing out at 30s). Fixed with cached,
   stale-while-revalidate worker checks (`status.py`).
2. **Status payload latency**: per-request DB/Redis/inspect composition
   tailed p95 (3.4s). Fixed with a 5s SWR payload cache + reused Redis
   client; `/health` stays uncached. (A lock-sharing deadlock introduced
   during this fix was caught by re-running the load test and fixed with
   separate locks.)
3. **DB pool sizing**: default 5+10 pool too small for concurrent sync
   handlers with nested sessions; 20+20 per process with pre-ping
   (`db/session.py`), sized against Postgres `max_connections`.

## Verdict & next step

Write SLO met; read SLOs met for health and missed by ~5–30% for
runs/status *on this shared, noisy host* (medians 67–88 ms are far inside
SLO). Re-run `scripts/load_test.py` on the production-sized host
(dedicated load generator, ≥4 cores free) to confirm read p95 < 300 ms
before public launch; the alert rules in `ops/prometheus` already page
on regressions against these SLOs.
