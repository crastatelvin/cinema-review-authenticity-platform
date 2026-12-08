# Deploying Cineverity (P4-06)

## Shape

- Images are built and signed in CI (`.github/workflows/release.yml`:
  SBOM + cosign keyless signing, P4-09); unsigned images are refused.
- Production runs `docker-compose.yml` + `docker-compose.prod.yml`
  (registry images by digest, internal-only db/redis, backend ×4 workers,
  restart-unless-stopped). TLS/DNS terminate at the host reverse proxy
  (see launch checklist P4-12).

## Procedure

```bash
# 1. Build + sign (CI does this on tags; locally:)
ops/sign-image.sh registry/cineverity-backend@sha256:<digest>
ops/sign-image.sh registry/cineverity-frontend@sha256:<digest>

# 2. Deploy staging first, smoke it, then production with the same digests:
ops/deploy.sh registry/cineverity-backend@sha256:<digest> \
              registry/cineverity-frontend@sha256:<digest> \
              http://127.0.0.1:8000
```

`ops/deploy.sh` verifies both signatures, pulls, migrates
(`alembic upgrade head`), rolls out, and runs `scripts/smoke_test.py`.

## Smoke tests (executed 2026-12-08 against a live server: 6/6 PASS)

- `/health` 200 with database ok
- `/api/v1/status` public shape (database/redis/worker components)
- `/api/v1/runs` requires auth (401 unauthenticated)
- Run creation 201 queued with the operator key
- `/metrics` requires auth; exposes `cineverity_run_terminal`

## Rollback

Re-run `ops/deploy.sh` with the previous digests (migrations are
reversible per-project policy; data restore via `docs/backup-restore.md`
if a migration went wrong).

## Configuration by environment

One `.env` per environment (template `.env.example`, parity-enforced):
staging and production differ only in secrets/keys/`ENV=production`
(which also enables the P4-01 gates: default-secret refusal, legacy key
off unless `LEGACY_API_KEY` set, secure session cookie).
