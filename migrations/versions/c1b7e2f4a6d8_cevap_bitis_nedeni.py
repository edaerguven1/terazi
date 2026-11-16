"""Cevaplara bitis nedeni eklendi."""

import sqlalchemy as sa
from alembic import op

revision: str = "c1b7e2f4a6d8"
down_revision: str | None = "9d62a1b7c430"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column(
        "answers",
        sa.Column("finish_reason", sa.String(length=32), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("answers", "finish_reason")
