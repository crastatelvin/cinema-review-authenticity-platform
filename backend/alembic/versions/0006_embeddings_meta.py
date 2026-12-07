"""review_embeddings gains model/dim/created_at provenance (P1-35)

Revision ID: 0006_embeddings_meta
Revises: 0005_timestamptz
"""

from alembic import op
import sqlalchemy as sa

revision = "0006_embeddings_meta"
down_revision = "0005_timestamptz"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("review_embeddings", sa.Column("model", sa.String(length=128), nullable=True))
    op.add_column("review_embeddings", sa.Column("dim", sa.Integer(), nullable=True))
    op.add_column(
        "review_embeddings",
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_column("review_embeddings", "created_at")
    op.drop_column("review_embeddings", "dim")
    op.drop_column("review_embeddings", "model")
