# ============================================================
# FICHIER: backend/app/api/v1/routes/videos.py
# DESCRIPTION: Endpoints pour les vidéos
# ============================================================

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
    Query,
    Request,
    Header,
)
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from typing import Optional, List
from datetime import datetime, timedelta
import logging
import traceback
import uuid

from ....core.database import get_db
from ....core.paths import THUMBNAILS_DIR, VIDEO_STORAGE_DIR
from ....core.security import create_media_token
from ....core.dependencies import (
    get_current_active_user,
    get_current_user_from_query_or_header,
)
from ....models.user import User
from ....models.subject import Subject
from ....models.video_script import VideoScript
from ....models.video_job import VideoJob, JobStatus as JobStatusModel
from ....models.video_quota import UserQuota
from ....models.video_quota_reservation import VideoQuotaReservation
from ....models.chapter import Chapter
from ....models.user_progress import UserProgress
from ....services.video.stream_renderer import StreamRenderer
from ....services.video.ia_service_client import IAServiceClient
from ....schemas.video_schemas import (
    VideoScriptResponse,
    VideoScriptDetailResponse,
    VideoListResponse,
    ChapterResponse,
    UserProgressResponse,
    UpdateProgressRequest,
    VideoReportRequest,
    VideoReportResponse,
    VideoQuotaResponse,
    VideoGenerationRequest,
    VideoGenerationResponse,
    VideoJobResponse,
     AnalyzeTopicRequest,
)
from ....repositories.video_repository import VideoRepository

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/videos", tags=["Videos"])




def _release_quota_reservation(db: Session, job_id: str) -> bool:
    """Release a pending quota reservation once, using its original quota periods."""
    reservation = (
        db.query(VideoQuotaReservation)
        .filter(VideoQuotaReservation.job_id == job_id)
        .with_for_update()
        .first()
    )
    if reservation is None or reservation.status != "reserved":
        return False

    quota = (
        db.query(UserQuota)
        .filter(UserQuota.user_id == reservation.user_id)
        .with_for_update()
        .first()
    )
    if quota is not None:
        seconds = max(0, int(reservation.reserved_seconds or 0))
        if quota.quota_date and quota.quota_date.date() == reservation.quota_date.date():
            quota.used_seconds_today = max(0, quota.used_seconds_today - seconds)
        if quota.week_start and quota.week_start == reservation.week_start:
            quota.used_seconds_week = max(0, quota.used_seconds_week - seconds)
        if quota.month_start and quota.month_start == reservation.month_start:
            quota.used_seconds_month = max(0, quota.used_seconds_month - seconds)

    reservation.status = "released"
    reservation.updated_at = datetime.utcnow()
    return True

def _require_video_access(db: Session, script_id: str, user: User) -> VideoScript:
    video = db.query(VideoScript).filter(VideoScript.id == script_id).first()
    is_admin = str(user.role or "").lower() == "admin"
    if video is None or not (video.is_validated or video.created_by == user.id or is_admin):
        raise HTTPException(status_code=404, detail="Vidéo non trouvée")
    return video


# ============================================================
# WORKER 1 : GÉNÉRATION DE SCRIPT (6-10 min)
# ============================================================

async def _process_video_job(job_id: str):
    """
    Traite un job de génération en arrière-plan.

    Pipeline :
      1. Générer le script et les scènes via ia-service
      2. Persister le VideoScript en base
      3. Rendre les scènes, synthétiser la narration et assembler le MP4
      4. Publier atomiquement le MP4, puis marquer le job READY
      5. Générer la miniature dans un thread séparé

    Le lecteur ne fait ensuite que servir le MP4 persistant.
    """
    from ....core.database import SessionLocal
    import re

    logger.critical(f"🚨🚨🚨 [VideoWorker] DÉMARRAGE POUR JOB {job_id} 🚨🚨🚨")

    def _extract_class_name(code: str, fallback: str = "MainScene") -> str:
        if not code:
            return fallback
        match = re.search(r'class\s+(\w+)\s*\(', code)
        return match.group(1) if match else fallback

    db = SessionLocal()
    temporary_video_path = None
    try:
        # ------------------------------------------------------------
        # Récupération du job
        # ------------------------------------------------------------
        job = db.query(VideoJob).filter_by(id=job_id).first()

        if not job:
            logger.critical(f"❌ [VideoWorker] Job {job_id} INTROUVABLE")
            return

        logger.critical(
            f"✅ [VideoWorker] Job trouvé : {job.id} | "
            f"status={job.status} | subject_id={job.subject_id}"
        )

        if job.status == JobStatusModel.CANCELLED:
            logger.critical(f"🚫 [VideoWorker] Job {job_id} annulé")
            return

        # ------------------------------------------------------------
        # ÉTAPE 1 : Génération du script via ia-service
        # ------------------------------------------------------------
        logger.critical(f"📝 [VideoWorker] ÉTAPE 1 : Appel ia-service...")

        job.status = JobStatusModel.GENERATING_CODE
        job.progress = 10
        job.started_at = datetime.utcnow()
        db.commit()

        # A worker may restart after the script has already been saved. Reuse
        # that immutable script instead of asking the model to generate it twice.
        video_script = (
            db.query(VideoScript).filter(VideoScript.id == job.script_id).first()
            if job.script_id
            else None
        )

        if video_script is not None and video_script.scenes:
            enriched_scenes = video_script.scenes
            script_data = {
                "title": video_script.title,
                "description": video_script.description,
            }
            total_duration = sum(
                float(scene.get("estimated_duration", 60))
                for scene in enriched_scenes
            )
            logger.info(
                "Reprise du rendu pour le script existant %s (%s scènes).",
                video_script.id,
                len(enriched_scenes),
            )
        else:
            requested_duration = int(job.estimated_duration_seconds or 180)
            requested_scenes = max(1, min(15, (requested_duration + 59) // 60))
            subject = (
                db.query(Subject).filter(Subject.id == job.subject_id).first()
                if job.subject_id is not None
                else None
            )

            ia = IAServiceClient()
            script_data = await ia.generate_script(
                prompt=job.prompt_context,
                duration_seconds=requested_duration,
                n_scenes=requested_scenes,
                subject=subject.name if subject else "Général",
                level=job.level or "4ème",
                language=job.language or "fr",
            )

            db.refresh(job)
            if job.status == JobStatusModel.CANCELLED:
                _release_quota_reservation(db, job_id)
                db.commit()
                logger.info("Job %s annulé pendant la génération du script.", job_id)
                return

            if not script_data or not script_data.get("scenes"):
                logger.error("Le service pédagogique n'a pas retourné de scènes pour %s.", job_id)
                job.status = JobStatusModel.FAILED
                job.error_message = "Le service pédagogique n'a pas pu générer le script."
                job.error_code = "IA_SERVICE_FAILED"
                _release_quota_reservation(db, job_id)
                db.commit()
                return

            scenes = script_data["scenes"]
            logger.info("Script reçu pour %s : %s scènes.", job_id, len(scenes))
            if len(scenes) > requested_scenes:
                scenes = scenes[:requested_scenes]

            enriched_scenes = []
            for i, scene in enumerate(scenes):
                manim_code = scene.get("manim_code", "")
                class_name = (
                    scene.get("class_name")
                    or _extract_class_name(manim_code, f"Scene{i:02d}")
                )
                enriched_scenes.append({
                    "id": scene.get("id", f"scene_{i+1}"),
                    "order": scene.get("order", i + 1),
                    "title": scene.get("title", f"Scène {i+1}"),
                    "concept": scene.get("concept", job.prompt_context),
                    "narration": scene.get("narration", ""),
                    "manim_code": manim_code,
                    "class_name": class_name,
                    "estimated_duration": scene.get("estimated_duration", 60),
                })

            total_duration = sum(
                float(scene.get("estimated_duration", 60))
                for scene in enriched_scenes
            )
            if not enriched_scenes or total_duration <= 0:
                raise RuntimeError("Le script pédagogique ne contient aucune scène valide.")
            if total_duration > requested_duration + 2:
                raise RuntimeError(
                    "La durée du script dépasse la durée réservée au quota."
                )

            job.status = JobStatusModel.SYNTHESIZING
            job.progress = 60
            db.commit()

            video_script = VideoScript(
                created_by=job.user_id,
                subject_id=job.subject_id,
                title=script_data.get("title", job.prompt_context[:100]),
                description=script_data.get("description"),
                level=job.level or "4ème",
                chapter="",
                tags=[],
                thumbnail_url=None,
                thumbnail_prompt=None,
                scenes=enriched_scenes,
                scene_count=len(enriched_scenes),
                estimated_duration_seconds=int(total_duration),
                language=job.language or "fr",
                is_validated=False,
                is_generated=True,
                version=1,
            )
            db.add(video_script)
            db.flush()

            # Persist the script reference in the same transaction as its row.
            # A restarted worker can then resume rendering this exact script.
            job.script_id = video_script.id
            db.commit()
            db.refresh(video_script)

            logger.info(
                "VideoScript %s persisté (%s scènes, %.0f secondes).",
                video_script.id,
                len(enriched_scenes),
                total_duration,
            )


        logger.critical(
            f"✅✅✅ [VideoWorker] VideoScript CRÉÉ : {video_script.id} "
            f"({len(enriched_scenes)} scènes) ✅✅✅"
        )

        # ------------------------------------------------------------
        # ÉTAPE 4 : RENDU MP4 AVANT READY
        # ------------------------------------------------------------
        # Le lecteur ne doit plus déclencher la synthèse vocale, Manim et
        # FFmpeg. Le fichier temporaire est publié atomiquement uniquement
        # après validation du rendu complet.
        job.script_id = video_script.id
        job.status = JobStatusModel.RENDERING
        job.progress = 70
        db.commit()

        rendered_filename = StreamRenderer.cache_key(
            video_script.id,
            enriched_scenes,
        )
        final_video_path = VIDEO_STORAGE_DIR / rendered_filename

        if not final_video_path.is_file() or final_video_path.stat().st_size <= 0:
            temporary_video_path = VIDEO_STORAGE_DIR / (
                f".{video_script.id}.{uuid.uuid4().hex}.part.mp4"
            )
            renderer = StreamRenderer()
            render_success = await renderer.render_video_to_file(
                script_id=video_script.id,
                scenes=enriched_scenes,
                output_path=str(temporary_video_path),
                language=job.language or "fr",
            )

            if (
                not render_success
                or not temporary_video_path.is_file()
                or temporary_video_path.stat().st_size <= 0
            ):
                raise RuntimeError(
                    "Le rendu MP4 est incomplet ou n'a produit aucun fichier."
                )

            db.refresh(job)
            if job.status == JobStatusModel.CANCELLED:
                temporary_video_path.unlink(missing_ok=True)
                temporary_video_path = None
                _release_quota_reservation(db, job_id)
                db.commit()
                logger.info("Job %s annulé pendant le rendu multimédia.", job_id)
                return

            temporary_video_path.replace(final_video_path)
            temporary_video_path = None
        else:
            logger.info(
                "MP4 final déjà présent pour le script %s; reprise sans nouveau rendu.",
                video_script.id,
            )

        logger.critical(
            f"✅ [VideoWorker] MP4 prêt : {final_video_path} "
            f"({final_video_path.stat().st_size} octets)"
        )

        # ------------------------------------------------------------
        # ÉTAPE 5 : FINALISATION DU JOB
        # ------------------------------------------------------------
        logger.critical(f"🏁 [VideoWorker] ÉTAPE 5 : Finalisation...")

        job.status = JobStatusModel.READY
        job.progress = 100
        job.completed_at = datetime.utcnow()
        job.actual_duration_seconds = int(total_duration)
        job.script_id = video_script.id
        job.video_url = f"/videos/{video_script.id}/stream"

        reservation = (
            db.query(VideoQuotaReservation)
            .filter(VideoQuotaReservation.job_id == job_id)
            .with_for_update()
            .first()
        )
        if reservation is not None and reservation.status == "reserved":
            reservation.status = "consumed"
            reservation.updated_at = datetime.utcnow()

        db.commit()

        logger.critical(
            f"✅✅✅ [VideoWorker] JOB {job_id} TERMINÉ → script {video_script.id} ✅✅✅"
        )

        # La miniature est non bloquante pour l'état READY, mais reste
        # traitée par le worker durable (pas par un thread daemon jetable).
        await _generate_thumbnail_for_script(video_script.id)

    except Exception as e:
        # Une erreur SQLAlchemy laisse la session en état failed jusqu'au
        # rollback. Sans cela, le job peut rester bloqué sur SYNTHESIZING.
        db.rollback()
        if temporary_video_path is not None:
            try:
                temporary_video_path.unlink(missing_ok=True)
            except OSError:
                logger.warning(
                    "Impossible de supprimer le MP4 temporaire %s",
                    temporary_video_path,
                )
        logger.critical(
            f"❌❌❌ [VideoWorker] ERREUR JOB {job_id} : "
            f"{type(e).__name__}: {e} ❌❌❌"
        )
        logger.critical(f"📋 [VideoWorker] Traceback :\n{traceback.format_exc()}")
        try:
            job = db.query(VideoJob).filter_by(id=job_id).first()
            if job:
                if job.status != JobStatusModel.CANCELLED:
                    job.status = JobStatusModel.FAILED
                    job.error_message = str(e)[:500]
                    job.error_code = "WORKER_ERROR"
                _release_quota_reservation(db, job_id)
                db.commit()
        except Exception:
            db.rollback()
            logger.exception("Impossible de finaliser l'échec/annulation du job %s", job_id)
    finally:
        db.close()
        logger.critical(f"🔚 [VideoWorker] Fin pour job {job_id}")


# ============================================================
# WORKER 2 : GÉNÉRATION DE MINIATURE (10-20s)
# ============================================================

async def _generate_thumbnail_for_script(script_id: str):
    """
    Génère la miniature d'un VideoScript en arrière-plan.

    ⚠️ Cette fonction est INDÉPENDANTE du pipeline vidéo.
    Elle est appelée APRÈS que le job soit marqué READY.
    """
    from ....core.database import SessionLocal
    from ....core.paths import THUMBNAILS_DIR

    logger.critical(
        f"🖼️🖼️🖼️ [ThumbnailWorker] DÉMARRAGE POUR SCRIPT {script_id} 🖼️🖼️🖼️"
    )

    db = SessionLocal()
    try:
        # 1. Récupérer le VideoScript
        script = db.query(VideoScript).filter(
            VideoScript.id == script_id
        ).first()

        if not script:
            logger.error(f"❌ [ThumbnailWorker] Script {script_id} introuvable")
            return

        logger.critical(
            f"✅ [ThumbnailWorker] Script trouvé : {script.title}"
        )

        # 2. Récupérer la matière
        subject_name = "Général"
        if script.subject_id:
            subject_obj = db.query(Subject).filter(
                Subject.id == script.subject_id
            ).first()
            if subject_obj:
                subject_name = subject_obj.name

        logger.critical(
            f"📚 [ThumbnailWorker] Matière : {subject_name}"
        )

        # 3. Préparer le chemin (ABSOLU)
        thumbnail_filename = f"{script_id}.png"
        thumbnail_path = THUMBNAILS_DIR / thumbnail_filename

        logger.critical(f"📁 [ThumbnailWorker] Chemin : {thumbnail_path}")

        # 4. Appeler ia-service
        logger.critical(f"🖼️ [ThumbnailWorker] Appel ia-service...")

        ia = IAServiceClient()
        thumbnail_bytes = await ia.generate_thumbnail(
            title=script.title,
            subject=subject_name,
            concept=script.title,
        )

        if not thumbnail_bytes:
            logger.warning(
                f"⚠️ [ThumbnailWorker] ia-service n'a pas retourné d'image"
            )
            return

        # 5. Sauvegarder le fichier
        thumbnail_path.write_bytes(thumbnail_bytes)

        logger.critical(
            f"💾 [ThumbnailWorker] Fichier écrit : {thumbnail_path} "
            f"({len(thumbnail_bytes)} octets)"
        )

        # 6. Mettre à jour le VideoScript
        script.thumbnail_url = f"/uploads/thumbnails/{thumbnail_filename}"
        db.commit()

        logger.critical(
            f"✅✅✅ [ThumbnailWorker] Miniature créée : {thumbnail_path} ✅✅✅"
        )

    except Exception as e:
        logger.exception(
            f"❌ [ThumbnailWorker] Erreur pour script {script_id}: "
            f"{type(e).__name__}: {e}"
        )
    finally:
        db.close()
        logger.critical(f"🔚 [ThumbnailWorker] Fin pour script {script_id}")


# ============================================================
# VIDÉOS EN COURS
# ============================================================

@router.get("/in-progress", response_model=VideoListResponse)
async def get_in_progress_videos(
    limit: int = Query(5, ge=1, le=20),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Récupère les vidéos en cours de visionnage."""
    progressions = db.query(UserProgress).filter(
        UserProgress.user_id == current_user.id,
        UserProgress.watched_seconds > 0,
        UserProgress.completed == False,
    ).order_by(
        UserProgress.last_watched_at.desc()
    ).limit(limit).all()

    videos = []
    for prog in progressions:
        video = db.query(VideoScript).filter(
            VideoScript.id == prog.script_id
        ).first()
        if video and (video.is_validated or video.created_by == current_user.id or str(current_user.role or "").lower() == "admin"):
            video_dict = video.to_dict()
            video_dict["user_progress"] = prog.to_dict()
            videos.append(VideoScriptResponse(**video_dict))

    return VideoListResponse(
        videos=videos,
        total=len(videos),
        page=1,
        page_size=limit,
        has_next=False,
    )


# ============================================================
# VIDÉOS RECOMMANDÉES
# ============================================================

@router.get("/recommended", response_model=VideoListResponse)
async def get_recommended_videos(
    limit: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Récupère les vidéos recommandées."""
    level = current_user.level or "3ème"

    visibility = or_(VideoScript.is_validated.is_(True), VideoScript.created_by == current_user.id)
    if str(current_user.role or "").lower() == "admin":
        visibility = True
    videos = db.query(VideoScript).filter(
        VideoScript.level == level,
        visibility,
    ).order_by(
        VideoScript.rating_average.desc(),
        VideoScript.views_count.desc(),
    ).limit(limit).all()

    return VideoListResponse(
        videos=[VideoScriptResponse(**v.to_dict()) for v in videos],
        total=len(videos),
        page=1,
        page_size=limit,
        has_next=False,
    )


# ============================================================
# VIDÉOS POPULAIRES
# ============================================================

@router.get("/popular", response_model=VideoListResponse)
async def get_popular_videos(
    limit: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Récupère les vidéos les plus populaires."""
    visibility = or_(VideoScript.is_validated.is_(True), VideoScript.created_by == current_user.id)
    if str(current_user.role or "").lower() == "admin":
        visibility = True
    videos = db.query(VideoScript).filter(visibility).order_by(
        VideoScript.views_count.desc(),
        VideoScript.rating_average.desc(),
    ).limit(limit).all()

    return VideoListResponse(
        videos=[VideoScriptResponse(**v.to_dict()) for v in videos],
        total=len(videos),
        page=1,
        page_size=limit,
        has_next=False,
    )


# ============================================================
# QUOTA VIDÉO
# ============================================================

@router.get("/quota", response_model=VideoQuotaResponse)
async def get_video_quota(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Récupère le quota vidéo de l'utilisateur."""
    quota = db.query(UserQuota).filter_by(user_id=current_user.id).first()

    if not quota:
        quota = UserQuota(
            user_id=current_user.id,
            daily_limit_seconds=1800,
            used_seconds_today=0,
        )
        db.add(quota)
        db.commit()
        db.refresh(quota)
    else:
        if quota.reset_if_needed():
            db.commit()
            db.refresh(quota)

    return VideoQuotaResponse(
        id=quota.id,
        user_id=quota.user_id,
        tier=quota.tier,
        daily_limit_seconds=quota.daily_limit_seconds,
        daily_limit_minutes=round(quota.daily_limit_seconds / 60, 1),
        used_seconds_today=quota.used_seconds_today,
        used_minutes_today=round(quota.used_seconds_today / 60, 1),
        remaining_seconds=quota.remaining_seconds,
        remaining_minutes=round(quota.remaining_seconds / 60, 1),
        used_percentage=quota.used_percentage,
        can_generate=quota.can_generate,
    )


# ============================================================
# GÉNÉRATION DE VIDÉO
# ============================================================

@router.post("/generate", response_model=VideoGenerationResponse)
async def generate_video(
    request: VideoGenerationRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    """Create a durable video job; a separate worker performs all long work."""
    if idempotency_key is not None:
        idempotency_key = idempotency_key.strip()
        if not idempotency_key or len(idempotency_key) > 128:
            raise HTTPException(status_code=400, detail="Clé d'idempotence invalide.")

        existing = (
            db.query(VideoQuotaReservation)
            .filter(
                VideoQuotaReservation.user_id == current_user.id,
                VideoQuotaReservation.idempotency_key == idempotency_key,
            )
            .first()
        )
        if existing is not None:
            existing_job = db.query(VideoJob).filter(VideoJob.id == existing.job_id).first()
            if existing_job is not None:
                quota = db.query(UserQuota).filter_by(user_id=current_user.id).first()
                remaining = (
                    max(0, quota.daily_limit_seconds - quota.used_seconds_today)
                    if quota is not None
                    else 0
                )
                return VideoGenerationResponse(
                    job_id=existing_job.id,
                    status=existing_job.status.value,
                    quota_remaining_seconds=remaining,
                    quota_remaining_minutes=round(remaining / 60, 1),
                    estimated_time_seconds=existing_job.estimated_duration_seconds,
                    message="Cette demande a déjà été enregistrée.",
                    video_url=existing_job.video_url,
                )

    subject = db.query(Subject).filter(Subject.id == request.subject_id).first()
    if subject is None:
        raise HTTPException(status_code=422, detail="Matière introuvable.")

    duration = int(request.duration_seconds or 180)
    if duration < 30 or duration > 600:
        raise HTTPException(status_code=422, detail="Durée de vidéo invalide.")

    selected_level = request.level or current_user.level or "3ème"
    prompt_context = request.prompt.strip()
    if request.answers:
        answer_lines = "\n".join(
            f"- {question_id} : {answer.strip()}"
            for question_id, answer in request.answers.items()
            if isinstance(answer, str) and answer.strip()
        )
        if answer_lines:
            prompt_context += (
                "\n\nPrécisions fournies par l'utilisateur :\n"
                f"{answer_lines}"
            )

    # The row lock protects quota checks on PostgreSQL. The conditional UPDATE
    # is also used so concurrent requests cannot overspend on databases that
    # do not implement SELECT FOR UPDATE (notably local SQLite).
    try:
        quota = (
            db.query(UserQuota)
            .filter_by(user_id=current_user.id)
            .with_for_update()
            .first()
        )
        if quota is None:
            quota = UserQuota(
                user_id=current_user.id,
                daily_limit_seconds=1800,
                used_seconds_today=0,
            )
            db.add(quota)
            try:
                db.flush()
            except IntegrityError:
                db.rollback()
                quota = (
                    db.query(UserQuota)
                    .filter_by(user_id=current_user.id)
                    .with_for_update()
                    .first()
                )
                if quota is None:
                    raise

        quota.reset_if_needed()
        db.flush()

        updated = (
            db.query(UserQuota)
            .filter(
                UserQuota.id == quota.id,
                UserQuota.used_seconds_today + duration <= UserQuota.daily_limit_seconds,
            )
            .update(
                {
                    UserQuota.used_seconds_today: UserQuota.used_seconds_today + duration,
                    UserQuota.used_seconds_week: UserQuota.used_seconds_week + duration,
                    UserQuota.used_seconds_month: UserQuota.used_seconds_month + duration,
                },
                synchronize_session=False,
            )
        )
        if updated != 1:
            db.rollback()
            quota = db.query(UserQuota).filter_by(user_id=current_user.id).first()
            remaining = (
                max(0, quota.daily_limit_seconds - quota.used_seconds_today)
                if quota is not None
                else 0
            )
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "QUOTA_EXCEEDED",
                    "message": "Votre quota restant ne permet pas cette durée de vidéo.",
                    "remaining_seconds": remaining,
                },
            )

        db.refresh(quota)

        job = VideoJob(
            user_id=current_user.id,
            prompt_context=prompt_context,
            concept=None,
            subject_id=request.subject_id,
            level=selected_level,
            language=request.language or "fr",
            status=JobStatusModel.PENDING,
            progress=0,
            estimated_duration_seconds=duration,
        )
        db.add(job)
        db.flush()

        reservation = VideoQuotaReservation(
            job_id=job.id,
            user_id=current_user.id,
            reserved_seconds=duration,
            idempotency_key=idempotency_key,
            status="reserved",
            quota_date=quota.quota_date,
            week_start=quota.week_start,
            month_start=quota.month_start,
        )
        db.add(reservation)
        db.commit()
        db.refresh(job)
        db.refresh(quota)

    except IntegrityError:
        db.rollback()
        if idempotency_key:
            existing = (
                db.query(VideoQuotaReservation)
                .filter(
                    VideoQuotaReservation.user_id == current_user.id,
                    VideoQuotaReservation.idempotency_key == idempotency_key,
                )
                .first()
            )
            if existing is not None:
                existing_job = db.query(VideoJob).filter(VideoJob.id == existing.job_id).first()
                if existing_job is not None:
                    quota = db.query(UserQuota).filter_by(user_id=current_user.id).first()
                    remaining = max(
                        0,
                        quota.daily_limit_seconds - quota.used_seconds_today,
                    ) if quota is not None else 0
                    return VideoGenerationResponse(
                        job_id=existing_job.id,
                        status=existing_job.status.value,
                        quota_remaining_seconds=remaining,
                        quota_remaining_minutes=round(remaining / 60, 1),
                        estimated_time_seconds=existing_job.estimated_duration_seconds,
                        message="Cette demande a déjà été enregistrée.",
                        video_url=existing_job.video_url,
                    )
        raise HTTPException(status_code=409, detail="La demande est déjà en cours ou en conflit.")
    except HTTPException:
        raise
    except Exception:
        db.rollback()
        logger.exception("Impossible d'enregistrer la demande de génération vidéo.")
        raise HTTPException(
            status_code=503,
            detail="Impossible d'enregistrer la génération pour le moment.",
        )

    return VideoGenerationResponse(
        job_id=job.id,
        status=job.status.value,
        quota_remaining_seconds=max(0, quota.daily_limit_seconds - quota.used_seconds_today),
        quota_remaining_minutes=round(
            max(0, quota.daily_limit_seconds - quota.used_seconds_today) / 60,
            1,
        ),
        estimated_time_seconds=duration,
        message="Demande enregistrée. La préparation démarre dans la file de traitement.",
    )


# ============================================================
# RÉGÉNÉRER LA MINIATURE
# ============================================================

@router.post("/{script_id}/regenerate-thumbnail")
async def regenerate_thumbnail(
    script_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Relance la génération de la miniature pour un script.
    Utile si la miniature a échoué ou si on veut la changer.
    """
    script = db.query(VideoScript).filter(VideoScript.id == script_id).first()
    if not script:
        raise HTTPException(404, detail="Script non trouvé")

    if script.created_by != current_user.id and str(current_user.role or "").lower() != "admin":
        raise HTTPException(status_code=403, detail="Action non autorisée")

    logger.info("Thumbnail regeneration requested for script %s", script_id)

    # L'exécution est attendue afin qu'aucun thread daemon ne soit perdu
    # lors d'un redémarrage du serveur. Le média principal reste déjà READY.
    await _generate_thumbnail_for_script(script_id)
    return {"message": "Traitement de la miniature terminé"}


# ============================================================
# PURGE DU CACHE
# ============================================================

@router.delete("/cache/purge")
async def purge_video_cache(
    current_user: User = Depends(get_current_active_user),
):
    """Purge tout le cache vidéo (administrateurs uniquement)."""
    if str(current_user.role or "").lower() != "admin":
        raise HTTPException(status_code=403, detail="Action réservée aux administrateurs.")
    removed = StreamRenderer.cleanup_cache(force=True)
    return {"purged": removed}


# ============================================================
# STATUT D'UN JOB
# ============================================================

@router.get("/status/{job_id}", response_model=VideoJobResponse)
async def get_job_status(
    job_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Récupère le statut d'un job."""
    job = db.query(VideoJob).filter(
        VideoJob.id == job_id,
        VideoJob.user_id == current_user.id,
    ).first()

    if not job:
        raise HTTPException(status_code=404, detail="Job non trouvé")

    return VideoJobResponse(
        id=job.id,
        user_id=job.user_id,
        prompt_context=job.prompt_context,
        concept=job.concept,
        status=job.status,
        progress=job.progress,
        estimated_duration_seconds=job.estimated_duration_seconds,
        actual_duration_seconds=job.actual_duration_seconds,
        elapsed_seconds=job.elapsed_seconds or 0,
        script_id=job.script_id,
        video_url=job.video_url,
        thumbnail_url=job.thumbnail_url,
        error_message=job.error_message,
        error_code=job.error_code,
        fallback_used=job.fallback_used or False,
        is_cached=job.is_cached or False,
        created_at=job.created_at.isoformat() if job.created_at else None,
        completed_at=job.completed_at.isoformat() if job.completed_at else None,
    )


# ============================================================
# ANNULER UN JOB
# ============================================================

@router.delete("/job/{job_id}")
async def cancel_job(
    job_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Annule un job."""
    job = db.query(VideoJob).filter(
        VideoJob.id == job_id,
        VideoJob.user_id == current_user.id,
    ).first()

    if not job:
        raise HTTPException(status_code=404, detail="Job non trouvé")

    if job.status in (JobStatusModel.READY, JobStatusModel.FAILED, JobStatusModel.CANCELLED):
        return {"message": "Le job est déjà terminé.", "status": job.status.value}

    job.status = JobStatusModel.CANCELLED
    job.error_message = "Génération annulée par l'utilisateur."
    _release_quota_reservation(db, job_id)
    db.commit()

    return {"message": "Annulation demandée. Le worker arrêtera le traitement à la prochaine étape.", "status": job.status.value}


# ============================================================
# VIDÉOS PAR MATIÈRE
# ============================================================

@router.get("/by-subject/{subject_id}", response_model=VideoListResponse)
async def get_videos_by_subject(
    subject_id: int,
    level: Optional[str] = Query(None),
    chapter: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Récupère les vidéos d'une matière."""
    effective_level = level or current_user.level or "3ème"

    repo = VideoRepository(db)
    videos, total = repo.get_videos_by_subject(
        subject_id=subject_id,
        level=effective_level,
        chapter=chapter,
        page=page,
        page_size=page_size,
        user_id=current_user.id,
        include_unvalidated=str(current_user.role or "").lower() == "admin",
    )

    videos_with_progress = []
    for video in videos:
        progress = repo.get_user_progress(current_user.id, video.id)
        video_dict = video.to_dict()
        if progress:
            video_dict["user_progress"] = progress.to_dict()
        videos_with_progress.append(VideoScriptResponse(**video_dict))

    return VideoListResponse(
        videos=videos_with_progress,
        total=total,
        page=page,
        page_size=page_size,
        has_next=(page * page_size) < total,
    )


# ============================================================
# CHAPITRES
# ============================================================

@router.get("/chapters/{subject_id}", response_model=List[ChapterResponse])
async def get_chapters_by_subject(
    subject_id: int,
    level: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Récupère les chapitres d'une matière."""
    effective_level = level or current_user.level or "3ème"
    repo = VideoRepository(db)
    chapters = repo.get_chapters_by_subject(subject_id, effective_level)

    chapters_with_count = []
    for chapter in chapters:
        video_count = repo.count_videos_in_chapter(
            subject_id=subject_id,
            level=effective_level,
            chapter=chapter.name,
            user_id=current_user.id,
            include_unvalidated=str(current_user.role or "").lower() == "admin",
        )
        completed_count = repo.count_completed_in_chapter(
            user_id=current_user.id,
            subject_id=subject_id,
            level=effective_level,
            chapter=chapter.name,
        )

        chapter_dict = chapter.to_dict()
        chapter_dict["video_count"] = video_count
        chapter_dict["completed_count"] = completed_count
        chapters_with_count.append(ChapterResponse(**chapter_dict))

    return chapters_with_count


# ============================================================
# STREAM DE LA VIDÉO
# ============================================================

@router.post("/{script_id}/playback-token")
async def create_video_playback_token(
    script_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Issue a short-lived token limited to a single stored video."""
    video = db.query(VideoScript).filter(VideoScript.id == script_id).first()
    if video is None:
        raise HTTPException(status_code=404, detail="Vidéo non trouvée.")

    _require_video_access(db, script_id, current_user)
    scenes = video.scenes or []
    if not scenes:
        raise HTTPException(status_code=422, detail="Cette vidéo ne contient aucune scène.")

    filename = StreamRenderer.cache_key(script_id, scenes)
    media_path = VIDEO_STORAGE_DIR / filename
    if not media_path.is_file() or media_path.stat().st_size <= 0:
        raise HTTPException(
            status_code=409,
            detail="Le fichier vidéo n'est pas encore disponible.",
        )

    lifetime = timedelta(minutes=30)
    media_token = create_media_token(
        user_id=current_user.id,
        media_id=script_id,
        expires_delta=lifetime,
    )
    return {
        "token": media_token,
        "expires_in": int(lifetime.total_seconds()),
        "media_type": "video/mp4",
    }


@router.get("/{script_id}/stream")
async def stream_video(
    script_id: str,
    token: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user_from_query_or_header),
    db: Session = Depends(get_db),
):
    """Sert exclusivement un MP4 déjà préparé.

    La lecture ne déclenche jamais TTS, Manim, FFmpeg ni un appel au service IA.
    Les vidéos historiques sans MP4 doivent être préparées par la commande
    backend/scripts/backfill_video_mp4.py avant de pouvoir être lues.
    """
    video = db.query(VideoScript).filter(VideoScript.id == script_id).first()
    if not video:
        raise HTTPException(404, detail="Vidéo non trouvée")

    _require_video_access(db, script_id, current_user)
    scenes = video.scenes or []
    if not scenes:
        raise HTTPException(422, detail="Cette vidéo ne contient aucune scène.")

    cache_filename = StreamRenderer.cache_key(script_id, scenes)
    video_path = VIDEO_STORAGE_DIR / cache_filename

    if not video_path.is_file() or video_path.stat().st_size <= 0:
        logger.warning(
            "MP4 absent pour la vidéo %s : lecture refusée sans lancer le rendu IA.",
            script_id,
        )
        raise HTTPException(
            status_code=409,
            detail=(
                "Le fichier vidéo est absent. "
                "Cette vidéo historique doit être convertie en MP4 avant lecture."
            ),
        )

    return FileResponse(
        path=str(video_path),
        media_type="video/mp4",
        filename=f"{script_id}.mp4",
        headers={
            "Content-Disposition": "inline; filename=" + script_id + ".mp4",
            "Accept-Ranges": "bytes",
            "Cache-Control": "private, max-age=3600",
        },
    )

# ============================================================
# DÉTAIL D'UNE VIDÉO
# ============================================================

@router.get("/{script_id}", response_model=VideoScriptDetailResponse)
async def get_video_detail(
    script_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Récupère le détail d'une vidéo."""
    repo = VideoRepository(db)
    video = repo.get_video_by_id(script_id)

    if not video:
        raise HTTPException(status_code=404, detail="Vidéo non trouvée")

    _require_video_access(db, script_id, current_user)
    repo.increment_views(script_id)
    progress = repo.get_user_progress(current_user.id, script_id)
    video_dict = video.to_dict()
    video_dict["scenes"] = video.scenes or []
    if progress:
        video_dict["user_progress"] = progress.to_dict()

    return VideoScriptDetailResponse(**video_dict)


# ============================================================
# PROGRESSION
# ============================================================

@router.post("/{script_id}/progress", response_model=UserProgressResponse)
async def update_progress(
    script_id: str,
    request: UpdateProgressRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Met à jour la progression."""
    _require_video_access(db, script_id, current_user)
    repo = VideoRepository(db)
    progress = repo.update_progress(
        user_id=current_user.id,
        script_id=script_id,
        last_position=request.last_position_seconds,
        watched_seconds=request.watched_seconds,
        completed=request.completed,
    )
    return UserProgressResponse(**progress.to_dict())


# ============================================================
# SIGNALEMENT
# ============================================================

@router.post("/{script_id}/report", response_model=VideoReportResponse)
async def report_video(
    script_id: str,
    request: VideoReportRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Signale une vidéo."""
    _require_video_access(db, script_id, current_user)
    repo = VideoRepository(db)
    report = repo.create_report(
        user_id=current_user.id,
        script_id=script_id,
        scene_id=request.scene_id,
        reason=request.reason,
        comment=request.comment,
    )
    return VideoReportResponse(**report.to_dict())


# ============================================================
# SUGGESTIONS
# ============================================================

@router.get("/{script_id}/suggestions")
async def get_video_suggestions(
    script_id: str,
    limit: int = Query(6, ge=1, le=20),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Retourne des suggestions."""
    video = _require_video_access(db, script_id, current_user)
    visibility = or_(VideoScript.is_validated.is_(True), VideoScript.created_by == current_user.id)
    if str(current_user.role or "").lower() == "admin":
        visibility = True
    candidates = db.query(VideoScript).filter(
        VideoScript.id != script_id,
        VideoScript.level == video.level,
        visibility,
    ).all()

    viewed_ids = {
        p.script_id for p in db.query(UserProgress).filter(
            UserProgress.user_id == current_user.id,
            UserProgress.completed == True,
        ).all()
    }

    scored = []
    for v in candidates:
        if v.id in viewed_ids:
            continue
        score = 0.0
        if v.subject_id == video.subject_id:
            score += 40
        if v.level == video.level:
            score += 25
        v_chapter = getattr(v, "chapter", None)
        video_chapter = getattr(video, "chapter", None)
        if v_chapter and video_chapter and v_chapter == video_chapter:
            score += 20
        score += min(10.0, (v.views_count or 0) / 100.0)
        score += min(5.0, v.rating_average or 0.0)
        scored.append((score, v))

    scored.sort(key=lambda x: -x[0])
    top = [v for _, v in scored[:limit]]

    return {
        "suggestions": [
            {
                "script_id": v.id,
                "title": v.title,
                "subject_name": v.subject.name if v.subject else None,
                "level": v.level,
                "duration_seconds": v.estimated_duration_seconds or 0,
                "views_count": v.views_count or 0,
                "rating_average": v.rating_average or 0.0,
                "thumbnail_url": v.thumbnail_url,
            }
            for v in top
        ]
    }
    
@router.post("/analyze-topic")
async def analyze_topic(
    request: AnalyzeTopicRequest,
    current_user: User = Depends(get_current_active_user),
):
    """
    Analyse un sujet et retourne :
    - La matière détectée
    - La notion identifiée
    - Les concepts clés
    - Des questions de clarification
    """
    logger.info(f"🧠 [Analyze] '{request.topic}' (niveau {request.level})")

    ia = IAServiceClient()
    result = await ia.analyze_topic(
        topic=request.topic,
        level=request.level,
    )

    if not result:
        raise HTTPException(
            status_code=500,
            detail="Impossible d'analyser le sujet",
        )

    return result