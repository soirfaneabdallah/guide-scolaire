"""Create persistent exercises and learner submissions.

Revision ID: 20270102_0003
Revises: 20270101_0002
Create Date: 2027-01-02

The initial bootstrap migration creates all registered metadata on a fresh
installation. checkfirst keeps this revision safe for both fresh and existing
databases.
"""

from alembic import op
import sqlalchemy as sa

from app.models.exercise import Exercise, ExerciseAttempt


revision = "20270102_0003"
down_revision = "20270101_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Exercise.__table__.create(bind=bind, checkfirst=True)
    ExerciseAttempt.__table__.create(bind=bind, checkfirst=True)

    inspector = sa.inspect(bind)
    columns = {column[\"name\"] for column in inspector.get_columns(\"exercise_attempts\")}\n    if \"reviewed_by\" not in columns:\n        op.add_column(\"exercise_attempts\", sa.Column(\"reviewed_by\", sa.Integer(), sa.ForeignKey(\"users.id\"), nullable=True))\n    if \"reviewed_at\" not in columns:\n        op.add_column(\"exercise_attempts\", sa.Column(\"reviewed_at\", sa.DateTime(timezone=True), nullable=True))\n

def downgrade() -> None:
    # Attempt records are learner assessment history. This migration deliberately
    # avoids deleting student evidence automatically during a rollback.
    pass
