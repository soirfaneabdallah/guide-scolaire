# ============================================================
# FICHIER: backend/app/models/__init__.py
# DESCRIPTION: Import centralisé de tous les modèles
# ============================================================

# Import order registers referenced tables before dependent tables.
from .user import User
from .subject import Subject, UserSubject
from .exercise import Exercise, ExerciseAttempt
from .video_script import VideoScript
from .chapter import Chapter
from .user_progress import UserProgress
from .video_report import VideoReport
from .chat_history import ChatHistory
from .book import Book
from .book_comment import BookComment
from .book_like import BookLike
from .comment_like import CommentLike
from .video_comment import VideoComment
from .password_reset_token import PasswordResetToken
from .video_job import VideoJob
from .video_quota import UserQuota
from .video_quota_reservation import VideoQuotaReservation

__all__ = [
    "User",
    "Subject",
    "UserSubject",
    "Exercise",
    "ExerciseAttempt",
    "VideoScript",
    "Chapter",
    "UserProgress",
    "VideoReport",
    "VideoComment",
    "ChatHistory",
    "Book",
    "BookComment",
    "BookLike",
    "CommentLike",
    "PasswordResetToken",
    "VideoJob",
    "UserQuota",
    "VideoQuotaReservation",
]
