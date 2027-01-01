"""Store educational objectives and prerequisites on each generated lesson.

Revision ID: 20270101_0002
Revises: 20270101_0001
Create Date: 2027-01-01
"""

from alembic import op
import sqlalchemy as sa


revision = "20270101_0002"
down_revision = "20270101_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("video_scripts"):
        return

    existing = {column["name"] for column in inspector.get_columns("video_scripts")}
    if "learning_objectives" not in existing:
        op.add_column(
            "video_scripts",
            sa.Column("learning_objectives", sa.JSON(), nullable=True),
        )
    if "prerequisites" not in existing:
        op.add_column(
            "video_scripts",
            sa.Column("prerequisites", sa.JSON(), nullable=True),
        )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("video_scripts"):
        return
    existing = {column["name"] for column in inspector.get_columns("video_scripts")}
    if "prerequisites" in existing:
        op.drop_column("video_scripts", "prerequisites")
    if "learning_objectives" in existing:
        op.drop_column("video_scripts", "learning_objectives")
