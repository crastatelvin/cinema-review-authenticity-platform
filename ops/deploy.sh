#!/usr/bin/env bash
# Staging -> production deploy (P4-06).
# Usage: ops/deploy.sh <backend-image@digest> <frontend-image@digest> [smoke-base-url]
# Refuses unsigned images (P4-09 gate), migrates, rolls out via the prod
# compose overlay, then runs smoke tests. Rollback: re-run with the
# previous digests.
set -euo pipefail

BACKEND_IMG="${1:?usage: deploy.sh <backend@digest> <frontend@digest> [base]}"
FRONTEND_IMG="${2:?usage: deploy.sh <backend@digest> <frontend@digest> [base]}"
BASE="${3:-http://127.0.0.1:8000}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

bash ops/verify-and-deploy.sh "$BACKEND_IMG"
bash ops/verify-and-deploy.sh "$FRONTEND_IMG"

export IMAGE_BACKEND="$BACKEND_IMG"
export IMAGE_FRONTEND="$FRONTEND_IMG"
COMPOSE="docker compose -f docker-compose.yml -f docker-compose.prod.yml"

$COMPOSE pull backend frontend
$COMPOSE up -d db redis
$COMPOSE run --rm backend alembic upgrade head
$COMPOSE up -d backend worker frontend

python3 scripts/smoke_test.py --base "$BASE" --api-key "${API_KEY:?set API_KEY for the smoke run creation check}"
echo "deploy complete: backend=$BACKEND_IMG frontend=$FRONTEND_IMG"
