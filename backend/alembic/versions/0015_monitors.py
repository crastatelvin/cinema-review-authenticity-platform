"""monitors, email_deliveries, email_suppressions (P3-06/P3-17)

Revision ID: 0015_monitors
Revises: 0014_webhooks
"""

from alembic import op
import sqlalchemy as sa

revision = "0015_monitors"
down_revision = "0014_webhooks"
branch_labels = None
depends_on = None

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "monitors",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("org_id", sa.BigInteger(), sa.ForeignKey("orgs.id"), nullable=False),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("title_id", sa.Integer(), sa.ForeignKey("titles.id"), nullable=True),
        sa.Column("query", sa.String(length=1024), nullable=False),
        sa.Column("schedule_cron", sa.String(length=128), nullable=False),
        sa.Column("webhook_endpoint_id", sa.BigInteger(), sa.ForeignKey("webhook_endpoints.id"), nullable=True),
        sa.Column("email_recipients", sa.JSON(), nullable=False),
        sa.Column("alert_threshold", sa.Float(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("last_run_id", sa.Integer(), nullable=True),
        sa.Column("last_checked_at", TZ, nullable=True),
        sa.Column("next_run_at", TZ, nullable=True),
        sa.Column("created_at", TZ, nullable=False),
    )
    op.create_index("ix_monitors_org_id", "monitors", ["org_id"])
    op.create_index("ix_monitors_next_run_at", "monitors", ["next_run_at"])

    op.create_table(
        "email_deliveries",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("monitor_id", sa.BigInteger(), sa.ForeignKey("monitors.id"), nullable=True),
        sa.Column("recipient", sa.String(length=320), nullable=False),
        sa.Column("subject", sa.String(length=256), nullable=False),
        sa.Column("body_preview", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", TZ, nullable=False),
    )
    op.create_index("ix_email_deliveries_monitor_id", "email_deliveries", ["monitor_id"])

    op.create_table(
        "email_suppressions",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("reason", sa.String(length=128), nullable=False),
        sa.Column("created_at", TZ, nullable=False),
    )
    op.create_index("uq_email_suppressions_email", "email_suppressions", ["email"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_email_suppressions_email", table_name="email_suppressions")
    op.drop_table("email_suppressions")
    op.drop_index("ix_email_deliveries_monitor_id", table_name="email_deliveries")
    op.drop_table("email_deliveries")
    op.drop_index("ix_monitors_next_run_at", table_name="monitors")
    op.drop_index("ix_monitors_org_id", table_name="monitors")
    op.drop_table("monitors")
