"""Create persistent exercises and learner submissions.

Revision ID: 20270102_0003
Revises: 20270101_0002
Create Date: 2027-01-02

The initial bootstrap migration creates registered metadata on fresh installs.
This revision creates missing exercise tables for existing databases.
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
    columns = {
        column["name"]
        for column in inspector.get_columns("exercise_attempts")
    }
    if "reviewed_by" not in columns:
        op.add_column(
            "exercise_attempts",
            sa.Column(
                "reviewed_by",
                sa.Integer(),
                sa.ForeignKey("users.id"),
                nullable=True,
            ),
        )
    if "reviewed_at" not in columns:
        op.add_column(
            "exercise_attempts",
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        )

    exercise_columns = {
        column["name"]
        for column in inspector.get_columns("exercises")
    }
    if "chapter_id" not in exercise_columns:
        op.add_column(
            "exercises",
            sa.Column("chapter_id", sa.Integer(), sa.ForeignKey("chapters.id"), nullable=True),
        )
    if "learning_objective" not in exercise_columns:
        op.add_column(
            "exercises",
            sa.Column("learning_objective", sa.Text(), nullable=True),
        )

    indexes = {item["name"] for item in inspector.get_indexes("exercises")}
    if "ix_exercises_chapter" not in indexes:
        op.create_index(
            "ix_exercises_chapter",
            "exercises",
            ["chapter_id", "level"],
            unique=False,
        )


def downgrade() -> None:
    # Learner submissions are assessment evidence. This revision intentionally
    # does not delete exercise or attempt records during an automatic rollback.
    pass
