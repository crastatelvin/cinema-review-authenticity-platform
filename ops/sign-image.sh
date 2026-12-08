#!/usr/bin/env bash
# Sign a built image digest (P4-09). Usage: ops/sign-image.sh <image@digest>
# Prefers cosign (keyed or keyless via OIDC in CI); falls back to recording
# the digest + sha256 of `docker save` output in ops/signed-images.txt.
set -euo pipefail

IMAGE="${1:?usage: sign-image.sh <image@digest>}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REGISTRY_FILE="$ROOT/ops/signed-images.txt"

if command -v cosign >/dev/null 2>&1; then
  if [ -n "${COSIGN_KEY:-}" ]; then
    cosign sign --key "$COSIGN_KEY" "$IMAGE"
  else
    cosign sign "$IMAGE"   # keyless OIDC (CI)
  fi
  echo "signed via cosign: $IMAGE"
else
  echo "cosign not found; recording digest fingerprint (install cosign for provenance verification)" >&2
  TAR_SHA="$(docker save "${IMAGE%%@*}" | sha256sum | awk '{print $1}')"
  echo "$IMAGE tar-sha256:$TAR_SHA $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "$REGISTRY_FILE"
fi
