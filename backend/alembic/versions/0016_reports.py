"""reports + corrections (P3-08/P3-14/P3-15)

Revision ID: 0016_reports
Revises: 0015_monitors
"""

from alembic import op
import sqlalchemy as sa

revision = "0016_reports"
down_revision = "0015_monitors"
branch_labels = None
depends_on = None

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "reports",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("runs.id"), nullable=False),
        sa.Column("org_id", sa.BigInteger(), sa.ForeignKey("orgs.id"), nullable=True),
        sa.Column("token", sa.String(length=64), nullable=False),
        sa.Column("visibility", sa.String(length=32), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("changelog", sa.JSON(), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column("expires_at", TZ, nullable=True),
        sa.Column("revoked_at", TZ, nullable=True),
        sa.Column("created_at", TZ, nullable=False),
    )
    op.create_index("uq_reports_token", "reports", ["token"], unique=True)
    op.create_index("ix_reports_run_id", "reports", ["run_id"])
    op.create_index("ix_reports_org_id", "reports", ["org_id"])

    op.create_table(
        "corrections",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("runs.id"), nullable=True),
        sa.Column("report_id", sa.BigInteger(), sa.ForeignKey("reports.id"), nullable=True),
        sa.Column("requester_type", sa.String(length=64), nullable=False),
        sa.Column("requester_contact", sa.String(length=512), nullable=False),
        sa.Column("claim", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("decision", sa.Text(), nullable=True),
        sa.Column("decided_at", TZ, nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", TZ, nullable=False),
    )
    op.create_index("ix_corrections_report_id", "corrections", ["report_id"])
    op.create_index("ix_corrections_status", "corrections", ["status"])


def downgrade() -> None:
    op.drop_index("ix_corrections_status", table_name="corrections")
    op.drop_index("ix_corrections_report_id", table_name="corrections")
    op.drop_table("corrections")
    op.drop_index("ix_reports_org_id", table_name="reports")
    op.drop_index("ix_reports_run_id", table_name="reports")
    op.drop_index("uq_reports_token", table_name="reports")
    op.drop_table("reports")
