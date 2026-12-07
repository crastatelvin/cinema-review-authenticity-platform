"""convert legacy naive datetime columns to timestamptz (P1-34)

Existing values were written by datetime.utcnow(), i.e. UTC wall time,
so ``USING col AT TIME ZONE 'UTC'`` preserves them exactly.

Revision ID: 0005_timestamptz
Revises: 0004_source_registry
"""

from alembic import op

revision = "0005_timestamptz"
down_revision = "0004_source_registry"
branch_labels = None
depends_on = None

COLUMNS = [
    ("movies", "created_at"),
    ("reviews", "posted_at"),
    ("reviews", "created_at"),
    ("analysis_jobs", "created_at"),
    ("analysis_jobs", "updated_at"),
]


def upgrade() -> None:
    for table, column in COLUMNS:
        op.execute(
            f"ALTER TABLE {table} ALTER COLUMN {column} TYPE TIMESTAMPTZ "
            f"USING {column} AT TIME ZONE 'UTC'"
        )


def downgrade() -> None:
    for table, column in COLUMNS:
        op.execute(
            f"ALTER TABLE {table} ALTER COLUMN {column} TYPE TIMESTAMP "
            f"USING {column} AT TIME ZONE 'UTC'"
        )
