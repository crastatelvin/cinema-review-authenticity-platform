"""annotations: human ground-truth labels (P2-01)

Revision ID: 0009_annotations
Revises: 0008_baseline_priors
"""

from alembic import op
import sqlalchemy as sa

revision = "0009_annotations"
down_revision = "0008_baseline_priors"
branch_labels = None
depends_on = None

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "annotations",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("review_id", sa.Integer(), sa.ForeignKey("reviews.id"), nullable=False),
        sa.Column("annotator_id", sa.String(length=128), nullable=False),
        sa.Column("label", sa.String(length=32), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("guideline_version", sa.String(length=32), nullable=False),
        sa.Column("created_at", TZ, nullable=False),
        sa.UniqueConstraint("review_id", "annotator_id", name="uq_annotations_review_annotator"),
    )
    op.create_index("ix_annotations_review_id", "annotations", ["review_id"])
    op.create_index("ix_annotations_annotator_id", "annotations", ["annotator_id"])
    op.create_index("ix_annotations_label", "annotations", ["label"])


def downgrade() -> None:
    op.drop_index("ix_annotations_label", table_name="annotations")
    op.drop_index("ix_annotations_annotator_id", table_name="annotations")
    op.drop_index("ix_annotations_review_id", table_name="annotations")
    op.drop_table("annotations")
