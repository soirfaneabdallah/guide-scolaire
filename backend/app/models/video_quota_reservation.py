"""Audit trail for quota reserved by an asynchronous video job."""

from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, UniqueConstraint

from app.core.database import Base


class VideoQuotaReservation(Base):
    """One quota reservation per video job; transitions are idempotent."""

    __tablename__ = "video_quota_reservations"
    __table_args__ = (
        UniqueConstraint("job_id", name="uq_video_quota_reservation_job"),
        UniqueConstraint("user_id", "idempotency_key", name="uq_video_quota_reservation_idempotency"),
    )

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(
        String(36),
        ForeignKey("video_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    reserved_seconds = Column(Integer, nullable=False)
    idempotency_key = Column(String(128), nullable=True)
    status = Column(String(20), nullable=False, default="reserved", index=True)

    # Record the quota periods in which this reservation was booked so a
    # late cancellation never subtracts usage from a newer day/week/month.
    quota_date = Column(DateTime, nullable=False)
    week_start = Column(DateTime, nullable=False)
    month_start = Column(DateTime, nullable=False)

    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    def __repr__(self) -> str:
        return (
            f"<VideoQuotaReservation job={self.job_id} "
            f"seconds={self.reserved_seconds} status={self.status}>"
        )
