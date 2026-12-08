"""orgs.plan (P3-13)

Revision ID: 0019_org_plan
Revises: 0018_audit
"""

from alembic import op
import sqlalchemy as sa

revision = "0019_org_plan"
down_revision = "0018_audit"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("orgs", sa.Column("plan", sa.String(length=32), nullable=False, server_default="free"))


def downgrade() -> None:
    op.drop_column("orgs", "plan")
