"""Register the trained deception v1 artifact as a registry candidate (P2-03).

Usage (backend/ cwd, DATABASE_URL set):
    python scripts/register_deception_v1.py [--approve --approved-by EMAIL]

Reads artifacts/deception-tfidf-v1.manifest.json for metrics and
registers artifact_uri as the committed joblib path. Approval is a
separate deliberate step (P2-18 governance).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
ARTIFACT = BACKEND_DIR / "artifacts" / "deception-tfidf-v1.joblib"
MANIFEST = BACKEND_DIR / "artifacts" / "deception-tfidf-v1.manifest.json"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--approve", action="store_true")
    parser.add_argument("--approved-by", default="cineverity-team")
    args = parser.parse_args()

    from app.db.session import SessionLocal
    from app.services import model_registry

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    with SessionLocal() as db:
        row = model_registry.register_version(
            db,
            name="cineverity-deception",
            task="deception",
            version="v1",
            artifact_uri=str(ARTIFACT),
            metrics=manifest["metrics"],
            card_md=(
                "# cineverity-deception v1\n\n"
                "TF-IDF (word 1-2g + char_wb 3-5g) union + balanced logistic regression, "
                "trained on the synthetic India corpus (silver labels, seed 42, split-by-title). "
                "Held-out by-title metrics in the registry row. Human-label retraining supersedes this artifact."
            ),
        )
        print(f"registered candidate id={row.id} status={row.status}")
        if args.approve:
            approved = model_registry.approve_version(
                db, name="cineverity-deception", task="deception", version="v1", approved_by=args.approved_by
            )
            print(f"approved: {approved.name}@{approved.version} by {approved.approved_by}")


if __name__ == "__main__":
    main()
