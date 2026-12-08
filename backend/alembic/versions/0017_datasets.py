"""datasets + dataset_items (P3-09)

Revision ID: 0017_datasets
Revises: 0016_reports
"""

from alembic import op
import sqlalchemy as sa

revision = "0017_datasets"
down_revision = "0016_reports"
branch_labels = None
depends_on = None

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "datasets",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("org_id", sa.BigInteger(), sa.ForeignKey("orgs.id"), nullable=True),
        sa.Column("name", sa.String(length=256), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("doi", sa.String(length=128), nullable=True),
        sa.Column("manifest", sa.JSON(), nullable=False),
        sa.Column("created_by", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", TZ, nullable=False),
    )
    op.create_index("ix_datasets_org_id", "datasets", ["org_id"])

    op.create_table(
        "dataset_items",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("dataset_id", sa.BigInteger(), sa.ForeignKey("datasets.id"), nullable=False),
        sa.Column("review_id", sa.Integer(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=False),
    )
    op.create_index("ix_dataset_items_dataset_id", "dataset_items", ["dataset_id"])


def downgrade() -> None:
    op.drop_index("ix_dataset_items_dataset_id", table_name="dataset_items")
    op.drop_table("dataset_items")
    op.drop_index("ix_datasets_org_id", table_name="datasets")
    op.drop_table("datasets")
