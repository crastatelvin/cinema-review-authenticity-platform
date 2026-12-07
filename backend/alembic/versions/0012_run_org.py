"""runs.org_id tenancy column (P3-02)

Revision ID: 0012_run_org
Revises: 0011_auth_orgs
"""

from alembic import op
import sqlalchemy as sa

revision = "0012_run_org"
down_revision = "0011_auth_orgs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("runs", sa.Column("org_id", sa.BigInteger(), sa.ForeignKey("orgs.id"), nullable=True))
    op.create_index("ix_runs_org_id", "runs", ["org_id"])


def downgrade() -> None:
    op.drop_index("ix_runs_org_id", table_name="runs")
    op.drop_column("runs", "org_id")
