#!/usr/bin/env bash
# Deploy gate (P4-09): refuses unsigned images.
# Usage: ops/verify-and-deploy.sh <image@digest>
# Verification: cosign verify when available; otherwise the digest must be
# present in ops/signed-images.txt. ALLOW_UNSIGNED_IMAGE=1 bypasses locally
# (loud warning; never in production CI).
set -euo pipefail

IMAGE="${1:?usage: verify-and-deploy.sh <image@digest>}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REGISTRY_FILE="$ROOT/ops/signed-images.txt"

if [ "${ALLOW_UNSIGNED_IMAGE:-0}" = "1" ]; then
  echo "WARNING: ALLOW_UNSIGNED_IMAGE=1 — deploying UNVERIFIED image $IMAGE" >&2
elif command -v cosign >/dev/null 2>&1; then
  cosign verify "$IMAGE" >/dev/null || { echo "cosign verification FAILED for $IMAGE; refusing deploy" >&2; exit 1; }
  echo "cosign verification ok: $IMAGE"
elif [ -f "$REGISTRY_FILE" ] && grep -q "^$IMAGE " "$REGISTRY_FILE"; then
  echo "digest present in signed-images registry: $IMAGE"
else
  echo "REFUSING deploy: $IMAGE is not signed (no cosign pass, no registry entry)." >&2
  echo "Sign it with ops/sign-image.sh, or set ALLOW_UNSIGNED_IMAGE=1 for local dev only." >&2
  exit 1
fi

echo "deploy gate passed for $IMAGE (wire the actual rollout here: compose pull/up, kubectl set image, ...)"
