"""model_versions registry (P2-12)

Revision ID: 0010_model_registry
Revises: 0009_annotations
"""

from alembic import op
import sqlalchemy as sa

revision = "0010_model_registry"
down_revision = "0009_annotations"
branch_labels = None
depends_on = None

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "model_versions",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("task", sa.String(length=64), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("artifact_uri", sa.String(length=1024), nullable=True),
        sa.Column("metrics", sa.JSON(), nullable=True),
        sa.Column("card_md", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("approved_by", sa.String(length=128), nullable=True),
        sa.Column("approved_at", TZ, nullable=True),
        sa.Column("created_at", TZ, nullable=False),
        sa.UniqueConstraint("name", "task", "version", name="uq_model_versions"),
    )
    op.create_index("ix_model_versions_name_task", "model_versions", ["name", "task"])


def downgrade() -> None:
    op.drop_index("ix_model_versions_name_task", table_name="model_versions")
    op.drop_table("model_versions")
