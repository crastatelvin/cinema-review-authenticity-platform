"""product_events (P3-20)

Revision ID: 0020_product_events
Revises: 0019_org_plan
"""

from alembic import op
import sqlalchemy as sa

revision = "0020_product_events"
down_revision = "0019_org_plan"
branch_labels = None
depends_on = None

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "product_events",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("org_id", sa.BigInteger(), sa.ForeignKey("orgs.id"), nullable=True),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", TZ, nullable=False),
    )
    op.create_index("ix_product_events_org_created", "product_events", ["org_id", "created_at"])
    op.create_index("ix_product_events_type", "product_events", ["event_type"])


def downgrade() -> None:
    op.drop_index("ix_product_events_type", table_name="product_events")
    op.drop_index("ix_product_events_org_created", table_name="product_events")
    op.drop_table("product_events")
