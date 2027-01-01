"""Authenticated exercise catalogue, publication and learner submission API."""

import logging
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session

from ....core.database import get_db
from ....core.dependencies import get_current_active_user
from ....models.exercise import Exercise, ExerciseAttempt
from ....models.chapter import Chapter
from ....models.subject import Subject
from ....models.user import User
from ....services.exercise_grading import grade_answer

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/exercises", tags=["Exercices pédagogiques"])

STAFF_ROLES = {"teacher", "admin", "educator"}


class ExerciseCreate(BaseModel):
    subject_id: int = Field(gt=0)
    chapter_id: Optional[int] = Field(default=None, gt=0)
    learning_objective: str = Field(default="", max_length=2000)
    title: str = Field(min_length=3, max_length=180)
    description: str = Field(default="", max_length=3000)
    question: str = Field(min_length=3, max_length=12000)
    level: str = Field(min_length=2, max_length=50)
    difficulty: str = Field(default="medium", pattern="^(easy|medium|hard)$")
    answer_type: str = Field(pattern="^(single_choice|numeric|short_text|open_text)$")
    choices: list[str] = Field(default_factory=list, max_length=8)
    correct_answer: Optional[str] = Field(default=None, max_length=500)
    accepted_answers: list[str] = Field(default_factory=list, max_length=20)
    numeric_tolerance: float = Field(default=0.01, ge=0, le=1000000)
    hints: list[str] = Field(default_factory=list, max_length=8)
    explanation: str = Field(default="", max_length=6000)
    points: int = Field(default=10, ge=1, le=100)
    time_limit_seconds: int = Field(default=300, ge=30, le=3600)


class ExerciseAttemptCreate(BaseModel):
    answer: str = Field(min_length=1, max_length=10000)
    submission_key: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        min_length=36,
        max_length=36,
    )


class TeacherReview(BaseModel):
    is_correct: bool
    score_percent: Optional[float] = Field(default=None, ge=0, le=100)
    feedback: str = Field(min_length=5, max_length=2000)


def _is_staff(user: User) -> bool:
    return str(user.role or "").strip().casefold() in STAFF_ROLES


def _require_staff(user: User) -> None:
    if not _is_staff(user):
        raise HTTPException(status_code=403, detail="Cette action est réservée aux enseignants.")


def _validate_answer_configuration(payload: ExerciseCreate) -> None:
    expected = (payload.correct_answer or "").strip()

    if payload.answer_type == "single_choice":
        choices = [choice.strip() for choice in payload.choices if choice.strip()]
        if len(choices) < 2 or len(choices) != len(set(choices)):
            raise HTTPException(status_code=422, detail="Un QCM doit proposer au moins deux choix distincts.")
        if not expected or expected not in choices:
            raise HTTPException(status_code=422, detail="La bonne réponse doit correspondre exactement à un des choix.")
    elif payload.answer_type == "numeric":
        if not expected:
            raise HTTPException(status_code=422, detail="La réponse numérique attendue est obligatoire.")
        try:
            parsed_expected = Decimal(expected.replace(",", "."))
        except InvalidOperation as exc:
            raise HTTPException(status_code=422, detail="La réponse attendue doit être numérique.") from exc
        if not parsed_expected.is_finite():
            raise HTTPException(status_code=422, detail="La réponse attendue doit être un nombre fini.")
    elif payload.answer_type == "short_text":
        if not expected and not payload.accepted_answers:
            raise HTTPException(status_code=422, detail="Une réponse attendue ou une variante acceptée est obligatoire.")
    elif payload.answer_type == "open_text" and expected:
        raise HTTPException(status_code=422, detail="Une réponse libre doit être corrigée par un enseignant.")


def _validated_chapter(db: Session, payload: ExerciseCreate) -> Optional[Chapter]:
    if payload.chapter_id is None:
        return None
    chapter = db.query(Chapter).filter(
        Chapter.id == payload.chapter_id,
        Chapter.subject_id == payload.subject_id,
    ).first()
    if chapter is None:
        raise HTTPException(
            status_code=422,
            detail="Le chapitre sélectionné n'appartient pas à cette matière.",
        )
    if chapter.level and chapter.level.strip().casefold() != payload.level.strip().casefold():
        raise HTTPException(
            status_code=422,
            detail="Le chapitre sélectionné ne correspond pas au niveau de l'exercice.",
        )
    return chapter


def _exercise_payload(
    exercise: Exercise,
    attempt_count: int = 0,
    is_completed: bool = False,
    last_score: Optional[float] = None,
    include_teacher_fields: bool = False,
) -> dict:
    payload = {
        "id": exercise.id,
        "title": exercise.title,
        "description": exercise.description or "",
        "question": exercise.question,
        "subject": exercise.subject.name if exercise.subject else "",
        "subject_id": exercise.subject_id,
        "subject_slug": exercise.subject.slug if exercise.subject else "",
        "chapter_id": exercise.chapter_id,
        "chapter": exercise.chapter.name if exercise.chapter else None,
        "learning_objective": exercise.learning_objective or "",
        "level": exercise.level,
        "difficulty": exercise.difficulty,
        "answer_type": exercise.answer_type,
        "choices": exercise.choices or [],
        "hints": exercise.hints or [],
        "points": exercise.points,
        "time_limit": exercise.time_limit_seconds,
        "is_completed": is_completed,
        "attempt_count": attempt_count,
        "last_score_percent": last_score,
        "status": "completed" if is_completed else ("in_progress" if attempt_count else "not_started"),
        "is_published": exercise.status == "published",
        "publication_status": exercise.status,
        "created_at": exercise.created_at.isoformat() if exercise.created_at else None,
    }
    if include_teacher_fields:
        payload.update({
            "correct_answer": exercise.correct_answer,
            "accepted_answers": exercise.accepted_answers or [],
            "numeric_tolerance": exercise.numeric_tolerance,
            "explanation": exercise.explanation or "",
            "publication_status": exercise.status,
        })
    return payload


def _attempt_payload(attempt: ExerciseAttempt, exercise: Exercise) -> dict:
    return {
        "attempt_id": attempt.id,
        "exercise_id": exercise.id,
        "attempt_number": attempt.attempt_number,
        "status": attempt.status,
        "is_correct": attempt.is_correct,
        "score_percent": attempt.score_percent,
        "feedback": attempt.feedback,
        "explanation": exercise.explanation if attempt.status in {"correct", "incorrect", "reviewed_correct", "reviewed_incorrect"} else None,
        "submitted_at": attempt.submitted_at.isoformat() if attempt.submitted_at else None,
    }


@router.get("")
def list_exercises(
    subject_id: Optional[int] = Query(None, gt=0),
    level: Optional[str] = Query(None, min_length=2, max_length=50),
    difficulty: Optional[str] = Query(None, pattern="^(easy|medium|hard)$"),
    include_drafts: bool = Query(False),
    limit: int = Query(30, ge=1, le=100),
    offset: int = Query(0, ge=0, le=100000),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """List published exercises; staff may additionally inspect their own drafts."""
    query = db.query(Exercise)
    if include_drafts:
        _require_staff(current_user)
        if str(current_user.role or "").casefold() == "admin":
            visibility = Exercise.status.in_(["published", "draft"])
        else:
            visibility = or_(
                Exercise.status == "published",
                (Exercise.created_by == current_user.id) & (Exercise.status == "draft"),
            )
        query = query.filter(visibility)
    else:
        query = query.filter(Exercise.status == "published")

    if subject_id is not None:
        query = query.filter(Exercise.subject_id == subject_id)
    if level:
        query = query.filter(Exercise.level == level)
    if difficulty:
        query = query.filter(Exercise.difficulty == difficulty)

    total = query.count()
    exercises = (
        query.order_by(Exercise.subject_id, Exercise.level, Exercise.created_at.desc())
        .offset(offset).limit(limit).all()
    )

    ids = [item.id for item in exercises]
    stats = {}
    if ids:
        rows = (
            db.query(
                ExerciseAttempt.exercise_id,
                func.count(ExerciseAttempt.id),
                func.max(case((ExerciseAttempt.is_correct.is_(True), 1), else_=0)),
            )
            .filter(ExerciseAttempt.user_id == current_user.id, ExerciseAttempt.exercise_id.in_(ids))
            .group_by(ExerciseAttempt.exercise_id).all()
        )
        stats = {
            exercise_id: (int(count), bool(mastered), None)
            for exercise_id, count, mastered in rows
        }
        latest_scores = (
            db.query(ExerciseAttempt.exercise_id, ExerciseAttempt.score_percent)
            .filter(
                ExerciseAttempt.user_id == current_user.id,
                ExerciseAttempt.exercise_id.in_(ids),
                ExerciseAttempt.score_percent.is_not(None),
            )
            .order_by(ExerciseAttempt.submitted_at.desc())
            .all()
        )
        for exercise_id, score in latest_scores:
            count, mastered, latest = stats[exercise_id]
            if latest is None:
                stats[exercise_id] = (count, mastered, float(score) if score is not None else None)

    items = []
    for exercise in exercises:
        count, mastered, score = stats.get(exercise.id, (0, False, None))
        items.append(_exercise_payload(exercise, count, mastered, float(score) if score is not None else None))
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/drafts/mine")
def list_my_exercise_drafts(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """List drafts that the current teacher is authorized to resume."""
    _require_staff(current_user)
    query = db.query(Exercise).filter(Exercise.status == "draft")
    if str(current_user.role or "").casefold() != "admin":
        query = query.filter(Exercise.created_by == current_user.id)

    drafts = query.order_by(Exercise.updated_at.desc(), Exercise.created_at.desc()).limit(100).all()
    return {
        "items": [
            _exercise_payload(exercise, include_teacher_fields=True)
            for exercise in drafts
        ],
        "total": len(drafts),
    }


@router.get("/progress/me")
def get_my_exercise_progress(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Return genuine server-side attempt statistics for the signed-in learner."""
    total = db.query(func.count(ExerciseAttempt.id)).filter(ExerciseAttempt.user_id == current_user.id).scalar() or 0
    correct = db.query(func.count(ExerciseAttempt.id)).filter(
        ExerciseAttempt.user_id == current_user.id,
        ExerciseAttempt.is_correct.is_(True),
    ).scalar() or 0
    graded = db.query(func.count(ExerciseAttempt.id)).filter(
        ExerciseAttempt.user_id == current_user.id,
        ExerciseAttempt.is_correct.is_not(None),
    ).scalar() or 0
    pending = db.query(func.count(ExerciseAttempt.id)).filter(
        ExerciseAttempt.user_id == current_user.id,
        ExerciseAttempt.status == "review_required",
    ).scalar() or 0
    mastered = db.query(func.count(func.distinct(ExerciseAttempt.exercise_id))).filter(
        ExerciseAttempt.user_id == current_user.id,
        ExerciseAttempt.is_correct.is_(True),
    ).scalar() or 0
    return {
        "total_attempts": int(total),
        "correct_attempts": int(correct),
        "pending_reviews": int(pending),
        "mastered_exercises": int(mastered),
        "accuracy_percent": round(100 * correct / graded, 1) if graded else 0.0,
    }


@router.get("/reviews/pending")
def get_pending_reviews(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """List written answers awaiting review for the teacher's own exercises."""
    _require_staff(current_user)
    query = (
        db.query(ExerciseAttempt, Exercise)
        .join(Exercise, Exercise.id == ExerciseAttempt.exercise_id)
        .filter(ExerciseAttempt.status == "review_required")
    )
    if str(current_user.role or "").casefold() != "admin":
        query = query.filter(Exercise.created_by == current_user.id)

    rows = query.order_by(ExerciseAttempt.submitted_at.asc()).limit(200).all()
    return {
        "items": [
            {
                "attempt_id": attempt.id,
                "exercise_id": exercise.id,
                "exercise_title": exercise.title,
                "question": exercise.question,
                "answer": attempt.answer,
                "student_id": attempt.user_id,
                "student_name": (
                    " ".join(part for part in [attempt.user.first_name, attempt.user.last_name] if part).strip()
                    if attempt.user and (attempt.user.first_name or attempt.user.last_name)
                    else f"Élève #{attempt.user_id}"
                ),
                "attempt_number": attempt.attempt_number,
                "submitted_at": attempt.submitted_at.isoformat() if attempt.submitted_at else None,
            }
            for attempt, exercise in rows
        ],
        "total": len(rows),
    }


@router.get("/attempts/me")
def get_my_attempts(
    exercise_id: Optional[str] = Query(None, min_length=36, max_length=36),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Allow learners to review the status and feedback of their own submissions."""
    query = db.query(ExerciseAttempt).filter(ExerciseAttempt.user_id == current_user.id)
    if exercise_id:
        query = query.filter(ExerciseAttempt.exercise_id == exercise_id)
    attempts = query.order_by(ExerciseAttempt.submitted_at.desc()).limit(limit).all()
    return {
        "items": [
            {
                **_attempt_payload(attempt, attempt.exercise),
                "answer": attempt.answer,
            }
            for attempt in attempts
        ],
        "total": len(attempts),
    }


@router.get("/{exercise_id}")
def get_exercise(
    exercise_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Return learner-safe exercise content without answer keys or corrections."""
    exercise = db.query(Exercise).filter(Exercise.id == exercise_id).first()
    if exercise is None:
        raise HTTPException(status_code=404, detail="Exercice introuvable.")
    if exercise.status != "published" and not (
        _is_staff(current_user)
        and (exercise.created_by == current_user.id or str(current_user.role or "").casefold() == "admin")
    ):
        raise HTTPException(status_code=404, detail="Exercice introuvable.")

    count = db.query(func.count(ExerciseAttempt.id)).filter(
        ExerciseAttempt.exercise_id == exercise.id,
        ExerciseAttempt.user_id == current_user.id,
    ).scalar() or 0
    mastered = db.query(ExerciseAttempt.id).filter(
        ExerciseAttempt.exercise_id == exercise.id,
        ExerciseAttempt.user_id == current_user.id,
        ExerciseAttempt.is_correct.is_(True),
    ).first() is not None
    latest = db.query(ExerciseAttempt.score_percent).filter(
        ExerciseAttempt.exercise_id == exercise.id,
        ExerciseAttempt.user_id == current_user.id,
        ExerciseAttempt.score_percent.is_not(None),
    ).order_by(ExerciseAttempt.submitted_at.desc()).first()
    return _exercise_payload(exercise, int(count), mastered, float(latest[0]) if latest else None)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_exercise(
    payload: ExerciseCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Create a draft. Teacher review and explicit publication are required."""
    _require_staff(current_user)
    _validate_answer_configuration(payload)
    subject = db.query(Subject).filter(Subject.id == payload.subject_id).first()
    if subject is None:
        raise HTTPException(status_code=404, detail="Matière introuvable.")
    chapter = _validated_chapter(db, payload)

    exercise = Exercise(
        subject_id=payload.subject_id,
        chapter_id=chapter.id if chapter else None,
        learning_objective=payload.learning_objective.strip(),
        created_by=current_user.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        question=payload.question.strip(),
        level=payload.level.strip(),
        difficulty=payload.difficulty,
        answer_type=payload.answer_type,
        choices=[item.strip() for item in payload.choices if item.strip()],
        correct_answer=(payload.correct_answer or "").strip() or None,
        accepted_answers=[item.strip() for item in payload.accepted_answers if item.strip()],
        numeric_tolerance=payload.numeric_tolerance,
        hints=[item.strip() for item in payload.hints if item.strip()],
        explanation=payload.explanation.strip(),
        points=payload.points,
        time_limit_seconds=payload.time_limit_seconds,
        status="draft",
    )
    db.add(exercise)
    db.commit()
    db.refresh(exercise)
    return {
        **_exercise_payload(exercise),
        "message": "Exercice enregistré comme brouillon. Publiez-le après vérification.",
    }


@router.put("/{exercise_id}")
def update_exercise_draft(
    exercise_id: str,
    payload: ExerciseCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Edit an existing draft. Published exercise content is immutable here."""
    _require_staff(current_user)
    exercise = db.query(Exercise).filter(Exercise.id == exercise_id).with_for_update().first()
    if exercise is None:
        raise HTTPException(status_code=404, detail="Brouillon introuvable.")
    if exercise.created_by != current_user.id and str(current_user.role or "").casefold() != "admin":
        raise HTTPException(status_code=403, detail="Vous ne pouvez pas modifier ce brouillon.")
    if exercise.status != "draft":
        raise HTTPException(status_code=409, detail="Seuls les brouillons peuvent être modifiés.")

    _validate_answer_configuration(payload)
    subject = db.query(Subject).filter(Subject.id == payload.subject_id).first()
    if subject is None:
        raise HTTPException(status_code=404, detail="Matière introuvable.")
    chapter = _validated_chapter(db, payload)

    exercise.subject_id = payload.subject_id
    exercise.chapter_id = chapter.id if chapter else None
    exercise.learning_objective = payload.learning_objective.strip()
    exercise.title = payload.title.strip()
    exercise.description = payload.description.strip()
    exercise.question = payload.question.strip()
    exercise.level = payload.level.strip()
    exercise.difficulty = payload.difficulty
    exercise.answer_type = payload.answer_type
    exercise.choices = [item.strip() for item in payload.choices if item.strip()]
    exercise.correct_answer = (payload.correct_answer or "").strip() or None
    exercise.accepted_answers = [item.strip() for item in payload.accepted_answers if item.strip()]
    exercise.numeric_tolerance = payload.numeric_tolerance
    exercise.hints = [item.strip() for item in payload.hints if item.strip()]
    exercise.explanation = payload.explanation.strip()
    exercise.points = payload.points
    exercise.time_limit_seconds = payload.time_limit_seconds

    db.commit()
    db.refresh(exercise)
    return {
        **_exercise_payload(exercise, include_teacher_fields=True),
        "message": "Brouillon mis à jour. Relisez-le avant publication.",
    }


@router.post("/{exercise_id}/publish")
def publish_exercise(
    exercise_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Publish a reviewed draft; only its author or an administrator may publish it."""
    _require_staff(current_user)
    exercise = db.query(Exercise).filter(Exercise.id == exercise_id).with_for_update().first()
    if exercise is None:
        raise HTTPException(status_code=404, detail="Exercice introuvable.")
    if exercise.created_by != current_user.id and str(current_user.role or "").casefold() != "admin":
        raise HTTPException(status_code=403, detail="Vous ne pouvez pas publier ce brouillon.")
    if exercise.status == "archived":
        raise HTTPException(status_code=409, detail="Un exercice archivé ne peut pas être publié.")
    exercise.status = "published"
    exercise.published_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(exercise)
    return {"id": exercise.id, "status": exercise.status, "published_at": exercise.published_at.isoformat()}


@router.post("/{exercise_id}/attempts", status_code=status.HTTP_201_CREATED)
def submit_exercise_attempt(
    exercise_id: str,
    payload: ExerciseAttemptCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Store and grade an answer once; open-ended work is routed to teacher review."""
    exercise = db.query(Exercise).filter(
        Exercise.id == exercise_id,
        Exercise.status == "published",
    ).first()
    if exercise is None:
        raise HTTPException(status_code=404, detail="Exercice introuvable.")

    existing = db.query(ExerciseAttempt).filter(
        ExerciseAttempt.user_id == current_user.id,
        ExerciseAttempt.submission_key == payload.submission_key,
    ).first()
    if existing is not None:
        if existing.exercise_id != exercise.id:
            raise HTTPException(status_code=409, detail="Cette clé de soumission a déjà été utilisée pour un autre exercice.")
        return _attempt_payload(existing, exercise)

    try:
        result = grade_answer(
            exercise.answer_type,
            payload.answer,
            exercise.correct_answer,
            exercise.accepted_answers or [],
            exercise.numeric_tolerance or 0.0,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    number = db.query(func.count(ExerciseAttempt.id)).filter(
        ExerciseAttempt.exercise_id == exercise.id,
        ExerciseAttempt.user_id == current_user.id,
    ).scalar() or 0
    attempt = ExerciseAttempt(
        exercise_id=exercise.id,
        user_id=current_user.id,
        submission_key=payload.submission_key,
        attempt_number=int(number) + 1,
        answer=payload.answer.strip(),
        is_correct=result["is_correct"],
        score_percent=result["score_percent"],
        status=result["status"],
        feedback=result["feedback"],
    )
    db.add(attempt)
    try:
        db.commit()
    except Exception:
        db.rollback()
        duplicate = db.query(ExerciseAttempt).filter(
            ExerciseAttempt.user_id == current_user.id,
            ExerciseAttempt.submission_key == payload.submission_key,
        ).first()
        if duplicate is None:
            logger.exception("Impossible d'enregistrer une tentative d'exercice.")
            raise HTTPException(status_code=500, detail="La réponse n'a pas pu être enregistrée.")
        if duplicate.exercise_id != exercise.id:
            raise HTTPException(status_code=409, detail="Cette clé de soumission a déjà été utilisée pour un autre exercice.")
        attempt = duplicate

    db.refresh(attempt)
    return _attempt_payload(attempt, exercise)


@router.post("/attempts/{attempt_id}/review")
def review_written_attempt(
    attempt_id: str,
    payload: TeacherReview,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Record a human teacher's mark and feedback for an open-ended answer."""
    _require_staff(current_user)
    row = (
        db.query(ExerciseAttempt, Exercise)
        .join(Exercise, Exercise.id == ExerciseAttempt.exercise_id)
        .filter(ExerciseAttempt.id == attempt_id)
        .with_for_update()
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Tentative introuvable.")
    attempt, exercise = row

    if str(current_user.role or "").casefold() != "admin" and exercise.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="Vous ne pouvez pas corriger cette tentative.")
    if attempt.status != "review_required":
        raise HTTPException(status_code=409, detail="Cette tentative a déjà été corrigée.")

    attempt.is_correct = payload.is_correct
    attempt.score_percent = (
        payload.score_percent
        if payload.score_percent is not None
        else (100.0 if payload.is_correct else 0.0)
    )
    attempt.status = "reviewed_correct" if payload.is_correct else "reviewed_incorrect"
    attempt.feedback = payload.feedback.strip()
    attempt.reviewed_by = current_user.id
    attempt.reviewed_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(attempt)
    return _attempt_payload(attempt, exercise)
