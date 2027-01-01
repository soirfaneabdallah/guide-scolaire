# ============================================================
# FICHIER: backend/app/models/video_quota.py
# DESCRIPTION: Modele UserQuota pour la gestion des quotas
# ============================================================

from sqlalchemy import Column, Integer, DateTime, ForeignKey, JSON, String
from datetime import datetime, timedelta
from app.core.database import Base


class UserQuota(Base):
    """Modele representant le quota video d'un utilisateur"""
    
    __tablename__ = "user_quotas"
    
    # Identifiants
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    
    # Configuration du quota
    tier = Column(String(20), default="free")  # free, premium, enterprise
    daily_limit_seconds = Column(Integer, default=1800)  # 30 min
    weekly_limit_seconds = Column(Integer, nullable=True)
    monthly_limit_seconds = Column(Integer, nullable=True)
    
    # Utilisation
    used_seconds_today = Column(Integer, default=0)
    used_seconds_week = Column(Integer, default=0)
    used_seconds_month = Column(Integer, default=0)
    
    # Reinitialisation
    quota_date = Column(DateTime, default=datetime.utcnow)
    week_start = Column(DateTime, default=datetime.utcnow)
    month_start = Column(DateTime, default=datetime.utcnow)
    
    # Extensions
    extra_allowed = Column(JSON, default={})
    
    def reset_if_needed(self) -> bool:
        """Reset daily, weekly and monthly counters at calendar boundaries."""
        now = datetime.utcnow()
        reset_needed = False

        day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        week_start = day_start - timedelta(days=day_start.weekday())
        month_start = day_start.replace(day=1)

        # Daily quota
        if self.quota_date is None or self.quota_date.date() < day_start.date():
            self.used_seconds_today = 0
            self.quota_date = day_start
            reset_needed = True
        elif self.quota_date != day_start:
            self.quota_date = day_start
            reset_needed = True

        # Weekly quota (Monday at midnight, not a rolling seven-day window)
        same_calendar_week = (
            self.week_start is not None
            and self.week_start.isocalendar()[:2] == week_start.isocalendar()[:2]
        )
        if not same_calendar_week:
            self.used_seconds_week = 0
            self.week_start = week_start
            reset_needed = True
        elif self.week_start != week_start:
            # Normalize legacy timestamps without losing usage booked this week.
            self.week_start = week_start
            reset_needed = True

        # Monthly quota
        if (
            self.month_start is None
            or self.month_start.year != month_start.year
            or self.month_start.month != month_start.month
        ):
            self.used_seconds_month = 0
            self.month_start = month_start
            reset_needed = True

        return reset_needed

    @property
    def remaining_seconds(self) -> int:
        """Remaining allowance across all configured quota periods."""
        self.reset_if_needed()
        remaining = [
            max(0, int(self.daily_limit_seconds or 0) - int(self.used_seconds_today or 0))
        ]
        if self.weekly_limit_seconds is not None:
            remaining.append(
                max(
                    0,
                    int(self.weekly_limit_seconds) - int(self.used_seconds_week or 0),
                )
            )
        if self.monthly_limit_seconds is not None:
            remaining.append(
                max(
                    0,
                    int(self.monthly_limit_seconds) - int(self.used_seconds_month or 0),
                )
            )
        return min(remaining)

    @property
    def can_generate(self) -> bool:
        """Can the learner reserve at least one second of video?"""
        return self.remaining_seconds > 0
    
    @property
    def used_percentage(self) -> float:
        """Pourcentage utilise aujourd'hui"""
        if self.daily_limit_seconds == 0:
            return 0
        return min(100, (self.used_seconds_today / self.daily_limit_seconds) * 100)
    
    def add_usage(self, seconds: int):
        """Ajoute des secondes utilisees"""
        self.used_seconds_today += seconds
        self.used_seconds_week += seconds
        self.used_seconds_month += seconds
    
    def to_dict(self) -> dict:
        """Convertit le modele en dictionnaire"""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "tier": self.tier,
            "daily_limit_seconds": self.daily_limit_seconds,
            "daily_limit_minutes": round(self.daily_limit_seconds / 60, 1),
            "weekly_limit_seconds": self.weekly_limit_seconds,
            "monthly_limit_seconds": self.monthly_limit_seconds,
            "used_seconds_today": self.used_seconds_today,
            "used_seconds_week": self.used_seconds_week,
            "used_seconds_month": self.used_seconds_month,
            "used_minutes_today": round(self.used_seconds_today / 60, 1),
            "remaining_seconds": self.remaining_seconds,
            "remaining_minutes": round(self.remaining_seconds / 60, 1),
            "used_percentage": self.used_percentage,
            "can_generate": self.can_generate,
            "quota_date": self.quota_date.isoformat() if self.quota_date else None,
            "extra_allowed": self.extra_allowed,
        }