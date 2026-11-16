"""Cevaplara sure ve token bilgileri eklendi."""

import sqlalchemy as sa
from alembic import op

revision: str = "9d62a1b7c430"
down_revision: str | None = "bdfba11ef5ae"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column("answers", sa.Column("latency_seconds", sa.Float(), nullable=True))
    op.add_column("answers", sa.Column("usage", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("answers", "usage")
    op.drop_column("answers", "latency_seconds")
