"""Application service for durable video-job processing.

HTTP routes only create/cancel jobs and read their state. This module owns the
long-running educational content/render pipeline and can be invoked from an
independent worker process.
"""

import logging
import re
import traceback
import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.paths import THUMBNAILS_DIR, VIDEO_STORAGE_DIR
from app.models.subject import Subject
from app.models.video_script import VideoScript
from app.models.video_job import VideoJob, JobStatus as JobStatusModel
from app.models.video_quota import UserQuota
from app.models.video_quota_reservation import VideoQuotaReservation
from app.services.video.stream_renderer import StreamRenderer
from app.services.video.ia_service_client import IAServiceClient

logger = logging.getLogger(__name__)


class VideoJobCancelled(RuntimeError):
    """Raised when a durable video job is cancelled between render stages."""


def discard_unpublished_script(db: Session, job_id: str) -> bool:
    """Remove the private, unvalidated script belonging to a cancelled job."""
    job = (
        db.query(VideoJob)
        .filter(VideoJob.id == job_id)
        .with_for_update()
        .first()
    )
    if job is None or not job.script_id:
        return False

    script = (
        db.query(VideoScript)
        .filter(
            VideoScript.id == job.script_id,
            VideoScript.created_by == job.user_id,
            VideoScript.is_validated.is_(False),
        )
        .with_for_update()
        .first()
    )
    if script is None:
        return False

    job.script_id = None
    db.flush()
    db.delete(script)
    return True


def release_quota_reservation(db: Session, job_id: str) -> bool:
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

async def process_video_job(job_id: str):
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
    from app.core.database import SessionLocal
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

        # Claim is conditional so a concurrent cancellation cannot be
        # overwritten by the worker starting its next stage.
        started_at = datetime.utcnow()
        started = (
            db.query(VideoJob)
            .filter(
                VideoJob.id == job_id,
                VideoJob.status != JobStatusModel.CANCELLED,
            )
            .update(
                {
                    VideoJob.status: JobStatusModel.GENERATING_CODE,
                    VideoJob.progress: 10,
                    VideoJob.started_at: started_at,
                    VideoJob.updated_at: started_at,
                },
                synchronize_session=False,
            )
        )
        db.commit()
        db.refresh(job)
        if started != 1 or job.status == JobStatusModel.CANCELLED:
            release_quota_reservation(db, job_id)
            db.commit()
            logger.info("Job %s annulé avant son démarrage.", job_id)
            return

        # ------------------------------------------------------------
        # ÉTAPE 1 : Génération du script via ia-service
        # ------------------------------------------------------------
        logger.critical(f"📝 [VideoWorker] ÉTAPE 1 : Appel ia-service...")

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
                release_quota_reservation(db, job_id)
                db.commit()
                logger.info("Job %s annulé pendant la génération du script.", job_id)
                return

            if not script_data or not script_data.get("scenes"):
                raise RuntimeError(
                    "Le service pédagogique n'a pas retourné de scènes exploitables."
                )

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
                    "phase": scene.get("phase", "explication"),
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

            # Atomically enter script persistence; cancellation must win
            # even if it races with completion of the LLM response.
            synthesizing_at = datetime.utcnow()
            synthesis_claimed = (
                db.query(VideoJob)
                .filter(
                    VideoJob.id == job_id,
                    VideoJob.status != JobStatusModel.CANCELLED,
                )
                .update(
                    {
                        VideoJob.status: JobStatusModel.SYNTHESIZING,
                        VideoJob.progress: 60,
                        VideoJob.updated_at: synthesizing_at,
                    },
                    synchronize_session=False,
                )
            )
            db.commit()
            db.refresh(job)
            if synthesis_claimed != 1 or job.status == JobStatusModel.CANCELLED:
                release_quota_reservation(db, job_id)
                db.commit()
                logger.info("Job %s annulé avant la persistance du script.", job_id)
                return

            video_script = VideoScript(
                created_by=job.user_id,
                subject_id=job.subject_id,
                title=script_data.get("title", job.prompt_context[:100]),
                description=script_data.get("description"),
                learning_objectives=script_data.get("learning_objectives", []),
                prerequisites=script_data.get("prerequisites", []),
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
        # Atomic stage transition: a concurrent cancellation must win over
        # the worker's move into RENDERING.
        render_started_at = datetime.utcnow()
        render_claimed = (
            db.query(VideoJob)
            .filter(
                VideoJob.id == job_id,
                VideoJob.status != JobStatusModel.CANCELLED,
            )
            .update(
                {
                    VideoJob.script_id: video_script.id,
                    VideoJob.status: JobStatusModel.RENDERING,
                    VideoJob.progress: 70,
                    VideoJob.updated_at: render_started_at,
                },
                synchronize_session=False,
            )
        )
        db.commit()
        db.refresh(job)
        if render_claimed != 1 or job.status == JobStatusModel.CANCELLED:
            discard_unpublished_script(db, job_id)
            release_quota_reservation(db, job_id)
            db.commit()
            logger.info("Job %s annulé avant le rendu multimédia.", job_id)
            return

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

            async def _report_scene_progress(completed: int, total: int) -> None:
                progress_db = SessionLocal()
                try:
                    active_job = (
                        progress_db.query(VideoJob)
                        .filter(VideoJob.id == job_id)
                        .first()
                    )
                    if active_job is None or active_job.status == JobStatusModel.CANCELLED:
                        raise VideoJobCancelled("Génération annulée pendant le rendu.")
                    active_job.progress = min(
                        95,
                        70 + int(25 * completed / max(1, total)),
                    )
                    active_job.updated_at = datetime.utcnow()
                    progress_db.commit()
                except Exception:
                    progress_db.rollback()
                    raise
                finally:
                    progress_db.close()

            render_success = await renderer.render_video_to_file(
                script_id=video_script.id,
                scenes=enriched_scenes,
                output_path=str(temporary_video_path),
                language=job.language or "fr",
                progress_callback=_report_scene_progress,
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
                discard_unpublished_script(db, job_id)
                release_quota_reservation(db, job_id)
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

        # Final state and quota consumption are one conditional transaction.
        # If cancellation committed first, READY must not overwrite CANCELLED.
        completed_at = datetime.utcnow()
        finalized = (
            db.query(VideoJob)
            .filter(
                VideoJob.id == job_id,
                VideoJob.status != JobStatusModel.CANCELLED,
            )
            .update(
                {
                    VideoJob.status: JobStatusModel.READY,
                    VideoJob.progress: 100,
                    VideoJob.completed_at: completed_at,
                    VideoJob.actual_duration_seconds: int(total_duration),
                    VideoJob.script_id: video_script.id,
                    VideoJob.video_url: f"/videos/{video_script.id}/stream",
                    VideoJob.updated_at: completed_at,
                },
                synchronize_session=False,
            )
        )
        if finalized != 1:
            db.rollback()
            db.refresh(job)
            try:
                final_video_path.unlink(missing_ok=True)
            except OSError:
                logger.warning("Impossible de supprimer le MP4 du job annulé %s.", job_id)
            discard_unpublished_script(db, job_id)
            release_quota_reservation(db, job_id)
            db.commit()
            logger.info("Job %s annulé avant la finalisation.", job_id)
            return

        reservation = (
            db.query(VideoQuotaReservation)
            .filter(VideoQuotaReservation.job_id == job_id)
            .with_for_update()
            .first()
        )
        if reservation is not None and reservation.status == "reserved":
            reservation.status = "consumed"
            reservation.updated_at = completed_at

        db.commit()
        db.refresh(job)

        logger.critical(
            f"✅✅✅ [VideoWorker] JOB {job_id} TERMINÉ → script {video_script.id} ✅✅✅"
        )

        # La miniature est non bloquante pour l'état READY, mais reste
        # traitée par le worker durable (pas par un thread daemon jetable).
        await generate_thumbnail_for_script(video_script.id)

    except VideoJobCancelled:
        db.rollback()
        if temporary_video_path is not None:
            try:
                temporary_video_path.unlink(missing_ok=True)
            except OSError:
                logger.warning("Impossible de supprimer le MP4 temporaire %s", temporary_video_path)
        discard_unpublished_script(db, job_id)
        release_quota_reservation(db, job_id)
        db.commit()
        logger.info("Job vidéo %s annulé pendant la préparation.", job_id)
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
            job = (
                db.query(VideoJob)
                .filter_by(id=job_id)
                .with_for_update()
                .first()
            )
            if job:
                if job.status == JobStatusModel.CANCELLED:
                    discard_unpublished_script(db, job_id)
                    release_quota_reservation(db, job_id)
                else:
                    max_retries = (
                        job.max_retries
                        if job.max_retries is not None
                        else 0
                    )
                    retries = int(job.error_retries or 0)
                    if retries < max_retries:
                        job.error_retries = retries + 1
                        job.status = JobStatusModel.PENDING
                        job.progress = 0
                        job.error_code = "WORKER_RETRY"
                        job.error_message = (
                            f"Incident temporaire : {str(e)[:300]}. "
                            f"Nouvelle tentative {job.error_retries}/{max_retries} programmée."
                        )
                        job.updated_at = datetime.utcnow()
                        logger.warning(
                            "Job %s remis en file (%s/%s).",
                            job_id,
                            job.error_retries,
                            max_retries,
                        )
                    else:
                        job.status = JobStatusModel.FAILED
                        job.error_message = str(e)[:500]
                        job.error_code = "WORKER_ERROR"
                        job.updated_at = datetime.utcnow()
                        release_quota_reservation(db, job_id)
                db.commit()
        except Exception:
            db.rollback()
            logger.exception("Impossible de finaliser l'échec/annulation du job %s", job_id)
    finally:
        db.close()
        logger.critical(f"🔚 [VideoWorker] Fin pour job {job_id}")

async def generate_thumbnail_for_script(script_id: str):
    """
    Génère la miniature d'un VideoScript en arrière-plan.

    ⚠️ Cette fonction est INDÉPENDANTE du pipeline vidéo.
    Elle est appelée APRÈS que le job soit marqué READY.
    """
    from app.core.database import SessionLocal
    from app.core.paths import THUMBNAILS_DIR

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
