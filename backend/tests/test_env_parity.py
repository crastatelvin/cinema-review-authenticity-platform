"""P0-18: .env.example documents every backend setting, and nothing else.

Two directions are enforced:
  1. Every Settings field appears in .env.example (no undocumented setting).
  2. Every key in .env.example is either a backend setting or an
     explicitly allowlisted frontend-server variable consumed by the
     Next.js proxy route (no documented-but-ignored setting).
"""

from pathlib import Path

from app.core.config import Settings

REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_EXAMPLE = REPO_ROOT / ".env.example"

# Consumed by frontend/app/api/backend/[...path]/route.ts (server-side
# only, P0-08). These are intentionally not backend Settings fields.
FRONTEND_SERVER_KEYS = {"BACKEND_URL", "API_KEY"}


def _documented_keys() -> set[str]:
    keys = set()
    for line in ENV_EXAMPLE.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, _ = line.partition("=")
        if sep:
            keys.add(key.strip())
    return keys


def test_every_backend_setting_is_documented():
    backend_keys = {field.upper() for field in Settings.model_fields}
    documented = _documented_keys()
    missing = backend_keys - documented
    assert not missing, f"Settings fields missing from .env.example: {sorted(missing)}"


def test_no_documented_key_is_ignored():
    backend_keys = {field.upper() for field in Settings.model_fields}
    documented = _documented_keys()
    ignored = documented - backend_keys - FRONTEND_SERVER_KEYS
    assert not ignored, (
        f".env.example keys consumed by nothing: {sorted(ignored)}. "
        "Remove them or add their consumer to the allowlist with justification."
    )
