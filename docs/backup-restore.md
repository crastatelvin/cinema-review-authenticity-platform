# Backup & Restore (P4-05)

Tool: `scripts/backup_restore.py` (logical JSONL dump + sha256 manifest;
restore suspends FK checks via `session_replication_role` and reinserts).
For very large databases use `pg_dump -Fc` / `pg_restore` instead — the
drill procedure and verification below are identical.

## Procedure

```bash
# nightly (cron/systemd timer), encrypted off-host storage
python scripts/backup_restore.py backup \
  --url "$DATABASE_URL" --out /var/backups/cineverity/$(date +%F)

# restore into a freshly migrated database at the same revision
python scripts/backup_restore.py restore \
  --url "$DATABASE_URL" --in /var/backups/cineverity/<date>

# verify row counts per table against the backup manifest
python scripts/backup_restore.py verify \
  --url "$DATABASE_URL" --in /var/backups/cineverity/<date>
```

Restore target schema must already be at the backup's Alembic revision
(`alembic upgrade head` on the empty target first, as in the drill).

## Drill record — 2026-12-08

- Source: local test database (38 tables, 85 rows).
- Backup: 0.32s wall, manifest with per-table sha256 written alongside.
- Restore: schema migrated to head, then restore completed in 0.27s.
- Verification: `verify` exited 0 — all 38 tables row-count-identical
  (runs 1=1, reviews 1=1, zero mismatches).

## RPO / RTO

- **RPO**: bounded by backup interval — nightly backups ⇒ at most 24h of
  writes lost; tighten to hourly WAL/logical shipping for production if
  the product needs it.
- **RTO (measured)**: ~0.3s restore for the drill dataset plus migration
  time; scales roughly linearly with data volume. Re-measure quarterly
  against a production-sized snapshot and record here.
