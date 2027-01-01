"""Create persistent exercises and learner submissions.

Revision ID: 20270102_0003
Revises: 20270101_0002
Create Date: 2027-01-02

The initial bootstrap migration creates all registered metadata on a fresh
installation. checkfirst keeps this revision safe for both fresh and existing
databases.
"""

from alembic import op

from app.models.exercise import Exercise, ExerciseAttempt


revision = "20270102_0003"
down_revision = "20270101_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Exercise.__table__.create(bind=bind, checkfirst=True)
    ExerciseAttempt.__table__.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    # Attempt records are learner assessment history. This migration deliberately
    # avoids deleting student evidence automatically during a rollback.
    pass
