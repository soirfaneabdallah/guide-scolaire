"""Persistent educational exercises and learner submissions."""

import uuid

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class Exercise(Base):
    """Teacher-authored exercise. Only published exercises are visible to learners."""

    __tablename__ = "exercises"
    __table_args__ = (
        Index("ix_exercises_visibility", "status", "subject_id", "level"),
        Index("ix_exercises_owner", "created_by", "status"),
        Index("ix_exercises_chapter", "chapter_id", "level"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False, index=True)
    chapter_id = Column(Integer, ForeignKey("chapters.id"), nullable=True, index=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    title = Column(String(180), nullable=False)
    description = Column(Text, nullable=False, default="")
    question = Column(Text, nullable=False)
    learning_objective = Column(Text, nullable=False, default="")
    level = Column(String(50), nullable=False, index=True)
    difficulty = Column(String(16), nullable=False, default="medium")
    answer_type = Column(String(24), nullable=False, default="short_text")
    choices = Column(JSON, nullable=False, default=list)
    correct_answer = Column(Text, nullable=True)
    accepted_answers = Column(JSON, nullable=False, default=list)
    numeric_tolerance = Column(Float, nullable=False, default=0.01)
    hints = Column(JSON, nullable=False, default=list)
    explanation = Column(Text, nullable=False, default="")
    points = Column(Integer, nullable=False, default=10)
    time_limit_seconds = Column(Integer, nullable=False, default=300)

    status = Column(String(16), nullable=False, default="draft", index=True)
    published_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    subject = relationship("Subject")
    chapter = relationship("Chapter")
    creator = relationship("User", foreign_keys=[created_by])
    attempts = relationship(
        "ExerciseAttempt",
        back_populates="exercise",
        cascade="all, delete-orphan",
    )


class ExerciseAttempt(Base):
    """Immutable record of one learner submission and its grading result."""

    __tablename__ = "exercise_attempts"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "submission_key",
            name="uq_exercise_attempt_user_submission",
        ),
        Index("ix_exercise_attempt_user_exercise", "user_id", "exercise_id"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    exercise_id = Column(
        String(36),
        ForeignKey("exercises.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    submission_key = Column(String(36), nullable=False)
    attempt_number = Column(Integer, nullable=False, default=1)

    answer = Column(Text, nullable=False)
    is_correct = Column(Boolean, nullable=True)
    score_percent = Column(Float, nullable=True)
    status = Column(String(24), nullable=False)
    feedback = Column(Text, nullable=False)
    submitted_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    reviewed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)

    exercise = relationship("Exercise", back_populates="attempts")
    user = relationship("User", foreign_keys=[user_id])
    reviewer = relationship("User", foreign_keys=[reviewed_by])
