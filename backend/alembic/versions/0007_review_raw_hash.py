"""reviews.raw_hash: renderer snapshot provenance (P1-28)

Revision ID: 0007_review_raw_hash
Revises: 0006_embeddings_meta
"""

from alembic import op
import sqlalchemy as sa

revision = "0007_review_raw_hash"
down_revision = "0006_embeddings_meta"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("reviews", sa.Column("raw_hash", sa.String(length=64), nullable=True))


def downgrade() -> None:
    op.drop_column("reviews", "raw_hash")
