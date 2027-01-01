"""Add durable reservation records for asynchronous video generation.

Revision ID: 20270101_0001
Revises:
Create Date: 2027-01-01
"""

from alembic import op
import sqlalchemy as sa


revision = "20270101_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if sa.inspect(bind).has_table("video_quota_reservations"):
        # Local development may already have created this table through
        # SQLAlchemy metadata before Alembic was initialized.
        return

    op.create_table(
        "video_quota_reservations",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("reserved_seconds", sa.Integer(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="reserved"),
        sa.Column("quota_date", sa.DateTime(), nullable=False),
        sa.Column("week_start", sa.DateTime(), nullable=False),
        sa.Column("month_start", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["video_jobs.id"],
            name="fk_video_quota_reservations_job_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_video_quota_reservations_user_id",
        ),
        sa.UniqueConstraint(
            "job_id",
            name="uq_video_quota_reservation_job",
        ),
        sa.UniqueConstraint(
            "user_id",
            "idempotency_key",
            name="uq_video_quota_reservation_idempotency",
        ),
    )
    op.create_index(
        "ix_video_quota_reservations_job_id",
        "video_quota_reservations",
        ["job_id"],
    )
    op.create_index(
        "ix_video_quota_reservations_user_id",
        "video_quota_reservations",
        ["user_id"],
    )
    op.create_index(
        "ix_video_quota_reservations_status",
        "video_quota_reservations",
        ["status"],
    )


def downgrade() -> None:
    bind = op.get_bind()
    if not sa.inspect(bind).has_table("video_quota_reservations"):
        return
    op.drop_index(
        "ix_video_quota_reservations_status",
        table_name="video_quota_reservations",
    )
    op.drop_index(
        "ix_video_quota_reservations_user_id",
        table_name="video_quota_reservations",
    )
    op.drop_index(
        "ix_video_quota_reservations_job_id",
        table_name="video_quota_reservations",
    )
    op.drop_table("video_quota_reservations")
