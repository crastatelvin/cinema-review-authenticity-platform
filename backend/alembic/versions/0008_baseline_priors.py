"""Seed v0 baseline priors (P1-36)

Revision ID: 0008_baseline_priors
Revises: 0007_review_raw_hash
"""

from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa

revision = "0008_baseline_priors"
down_revision = "0007_review_raw_hash"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Single-repo project: reuse the canonical prior list to avoid drift.
    from app.engine.baselines import prior_rows

    op.bulk_insert(
        sa.table(
            "baselines",
            sa.column("dimension", sa.String()),
            sa.column("cohort_key", sa.String()),
            sa.column("metric", sa.String()),
            sa.column("value", sa.Float()),
            sa.column("n", sa.Integer()),
            sa.column("source", sa.String()),
            sa.column("version", sa.String()),
            sa.column("computed_at", sa.DateTime(timezone=True)),
        ),
        [{**row, "computed_at": datetime.now(timezone.utc)} for row in prior_rows],
    )


def downgrade() -> None:
    op.execute("DELETE FROM baselines WHERE version = 'v0-priors'")
