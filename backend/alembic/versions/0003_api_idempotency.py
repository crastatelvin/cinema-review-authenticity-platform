"""api_idempotency store for replay-safe writes (P1-04, plan §6.5)

Revision ID: 0003_api_idempotency
Revises: 0002_schema_v2
"""

from alembic import op
import sqlalchemy as sa

revision = "0003_api_idempotency"
down_revision = "0002_schema_v2"
branch_labels = None
depends_on = None

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "api_idempotency",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("org_id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(length=255), nullable=False),
        sa.Column("request_hash", sa.String(length=64), nullable=False),
        sa.Column("response", sa.JSON(), nullable=False),
        sa.Column("status", sa.Integer(), nullable=False),
        sa.Column("created_at", TZ, nullable=False),
        sa.Column("expires_at", TZ, nullable=False),
        sa.UniqueConstraint("org_id", "key", name="uq_api_idempotency_org_key"),
    )
    op.create_index("ix_api_idempotency_org_id", "api_idempotency", ["org_id"])
    op.create_index("ix_api_idempotency_expires_at", "api_idempotency", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_api_idempotency_expires_at", table_name="api_idempotency")
    op.drop_index("ix_api_idempotency_org_id", table_name="api_idempotency")
    op.drop_table("api_idempotency")
