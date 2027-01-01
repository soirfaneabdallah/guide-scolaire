"""Bootstrap application tables for existing and new databases.

Revision ID: 20270101_0001
Revises:
Create Date: 2027-01-01

This first migration is deliberately additive and idempotent. It creates any
missing tables from the application's current SQLAlchemy metadata without
dropping or rewriting existing tables. Later revisions add explicit changes
to already-existing tables.
"""

from alembic import op

from app.core.database import Base
from app import models  # noqa: F401 - register all metadata before create_all


revision = "20270101_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create missing application tables without disturbing existing data."""
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, checkfirst=True)


def downgrade() -> None:
    """Do not drop the application schema from a populated school platform."""
    # This is a baseline bootstrap revision. A destructive drop_all() here
    # could erase student accounts, courses, reports, and learning progress.
    # Schema rollbacks must be implemented as explicit, reviewed migrations.
    pass
