# ============================================================
# FICHIER: backend/app/services/video/orchestration_service.py
# DESCRIPTION: Service d'orchestration de la génération vidéo
# ============================================================

import logging
import uuid
from typing import Optional
from datetime import datetime

from sqlalchemy.orm import Session

from ....core.database import SessionLocal
from ....core.paths import VIDEO_STORAGE_DIR
from ....models.video_job import VideoJob, JobStatus
from ....models.video_script import VideoScript
from ....models.video_quota import UserQuota
from .ia_service_client import IAServiceClient
from .stream_renderer import StreamRenderer

logger = logging.getLogger(__name__)


class VideoOrchestrationService:
    """
    Orchestre la génération d'une vidéo :
    1. Crée le job
    2. Appelle ia-service pour générer le script
    3. Persiste le VideoScript en BDD
    4. Met à jour le job

    Le script et le MP4 final sont persistés avant que le job passe à READY.
    Le streaming ne fait ensuite que servir le fichier MP4.
    """

    def __init__(self, db: Session):
        self.db = db

    # ============================================================
    # CRÉATION DU JOB
    # ============================================================

    async def start_generation(
        self,
        user_id: int,
        prompt: str,
        concept: Optional[str] = None,
        level: Optional[str] = None,
        duration_seconds: int = 180,
        language: str = "fr",
        subject_id: Optional[int] = None,
    ) -> VideoJob:
        """
        Crée un VideoJob (statut PENDING) et le retourne.
        Le traitement réel se fait dans `process_job`.
        """
        logger.info(
            f"🎬 [Orchestration] Nouveau job : user={user_id}, "
            f"subject_id={subject_id}, level={level}"
        )

        job = VideoJob(
            user_id=user_id,
            prompt_context=prompt,
            concept=concept,
            subject_id=subject_id,      # ✅ Stocker la matière
            level=level,                 # ✅ Stocker le niveau
            language=language,
            status=JobStatus.PENDING,
            progress=0,
            estimated_duration_seconds=duration_seconds,
        )

        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)

        logger.info(f"✅ [Orchestration] Job créé : {job.id}")
        return job

    # ============================================================
    # TRAITEMENT DU JOB (worker)
    # ============================================================

    async def process_job(self, job_id: str, quota_id: int) -> None:
        """
        Traite un job en arrière-plan :
        1. Appelle ia-service pour générer le script
        2. Persiste le VideoScript
        3. Met à jour le job et le quota
        """
        logger.info(f"🎬 [Worker] Démarrage du job {job_id}")

        # ⚠️ Nouvelle session DB (car background task)
        db = SessionLocal()

        temporary_video_path = None
        try:
            # 1. Récupérer le job
            job = db.query(VideoJob).filter(VideoJob.id == job_id).first()
            if not job:
                logger.error(f"❌ [Worker] Job {job_id} introuvable")
                return

            if job.status == JobStatus.CANCELLED:
                logger.info(f"🚫 [Worker] Job {job_id} déjà annulé")
                return

            # 2. Marquer comme en cours
            job.status = JobStatus.GENERATING_CODE
            job.progress = 10
            job.started_at = datetime.utcnow()
            db.commit()

            logger.info(f"🔄 [Worker] {job_id} → Appel ia-service")

            # 3. Appeler ia-service
            ia = IAServiceClient()
            script_data = await ia.generate_script(
                prompt=job.prompt_context,
                duration_seconds=job.estimated_duration_seconds or 180,
                n_scenes=8,
            )

            if not script_data or not script_data.get("scenes"):
                logger.error(f"❌ [Worker] ia-service n'a pas retourné de script")
                job.status = JobStatus.FAILED
                job.error_message = "ia-service n'a pas pu générer le script"
                job.error_code = "IA_SERVICE_FAILED"
                db.commit()
                return

            scenes = script_data["scenes"]
            logger.info(f"✅ [Worker] Script reçu : {len(scenes)} scènes")

            # 4. Mettre à jour le progress
            job.status = JobStatus.SYNTHESIZING
            job.progress = 60
            db.commit()

            # 5. Créer le VideoScript.
            total_duration = sum(
                float(s.get("estimated_duration", s.get("duration", 10.0)))
                for s in scenes
            )
            if job.subject_id is None:
                raise ValueError("Une matière est obligatoire pour créer une vidéo.")

            video_script = VideoScript(
                created_by=job.user_id,
                subject_id=job.subject_id,
                level=job.level or "4ème",
                title=script_data.get("title", job.prompt_context[:100]),
                description=script_data.get("description"),
                chapter="",
                tags=[],
                scenes=scenes,
                scene_count=len(scenes),
                estimated_duration_seconds=int(total_duration),
                is_generated=True,
                language=job.language or "fr",
            )
            db.add(video_script)
            db.commit()
            db.refresh(video_script)

            logger.info(
                "✅ [Worker] VideoScript créé : %s (subject_id=%s, level=%s, "
                "%s scènes, %.0fs)",
                video_script.id,
                job.subject_id,
                job.level,
                len(scenes),
                total_duration,
            )

            # 6. Préparer et publier le MP4 avant le statut READY.
            job.script_id = video_script.id
            job.status = JobStatus.RENDERING
            job.progress = 75
            db.commit()

            rendered_filename = StreamRenderer.cache_key(
                video_script.id,
                scenes,
            )
            final_video_path = VIDEO_STORAGE_DIR / rendered_filename
            temporary_video_path = VIDEO_STORAGE_DIR / (
                f".{video_script.id}.{uuid.uuid4().hex}.part.mp4"
            )

            renderer = StreamRenderer()
            render_success = await renderer.render_video_to_file(
                script_id=video_script.id,
                scenes=scenes,
                output_path=str(temporary_video_path),
                language=job.language or "fr",
            )
            if (
                not render_success
                or not temporary_video_path.is_file()
                or temporary_video_path.stat().st_size <= 0
            ):
                raise RuntimeError("Le rendu MP4 est incomplet ou absent.")

            temporary_video_path.replace(final_video_path)
            temporary_video_path = None

            # 7. Finaliser le job seulement après publication du MP4.
            job.status = JobStatus.READY
            job.progress = 100
            job.completed_at = datetime.utcnow()
            job.actual_duration_seconds = int(total_duration)
            job.script_id = video_script.id
            job.video_url = f"/videos/{video_script.id}/stream"

            # 8. Mettre à jour le quota
            quota = db.query(UserQuota).filter(UserQuota.id == quota_id).first()
            if quota:
                quota.add_usage(int(total_duration))
                logger.info(
                    f"📊 [Worker] Quota mis à jour : "
                    f"+{int(total_duration)}s utilisés"
                )

            db.commit()
            logger.info(f"✅ [Worker] Job {job_id} terminé → script {video_script.id}")

        except Exception as e:
            db.rollback()
            if temporary_video_path is not None:
                try:
                    temporary_video_path.unlink(missing_ok=True)
                except OSError:
                    logger.warning(
                        "Impossible de supprimer le MP4 temporaire %s",
                        temporary_video_path,
                    )
            logger.exception(f"❌ [Worker] Erreur job {job_id}: {e}")
            try:
                job = db.query(VideoJob).filter(VideoJob.id == job_id).first()
                if job:
                    job.status = JobStatus.FAILED
                    job.error_message = str(e)[:500]
                    job.error_code = "WORKER_ERROR"
                    db.commit()
            except Exception:
                pass
        finally:
            db.close()

    # ============================================================
    # RÉCUPÉRATION DU JOB
    # ============================================================

    async def get_job(self, job_id: str, user_id: int) -> Optional[VideoJob]:
        """Récupère un job (vérifie qu'il appartient à l'utilisateur)."""
        job = self.db.query(VideoJob).filter(
            VideoJob.id == job_id,
            VideoJob.user_id == user_id,
        ).first()
        return job

    # ============================================================
    # PROGRESSION DÉTAILLÉE
    # ============================================================

    async def get_progress(self, job_id: str, user_id: int):
        """
        Retourne la progression détaillée d'un job.
        """
        job = await self.get_job(job_id, user_id)
        if not job:
            return None

        # Estimer le temps restant
        elapsed = job.elapsed_seconds or 0
        estimated_total = job.estimated_duration_seconds or 360
        remaining = max(0, estimated_total - elapsed)

        # Déterminer l'étape actuelle
        step_map = {
            JobStatus.PENDING: "En attente",
            JobStatus.GENERATING_CODE: "Génération du code Manim",
            JobStatus.RENDERING: "Rendu de l'animation",
            JobStatus.SYNTHESIZING: "Synthèse vocale",
            JobStatus.ASSEMBLING: "Montage final",
            JobStatus.READY: "Terminé",
            JobStatus.FAILED: "Échec",
            JobStatus.CANCELLED: "Annulé",
        }

        return {
            "job_id": job.id,
            "status": job.status,
            "progress": job.progress,
            "step": step_map.get(job.status, "Inconnu"),
            "elapsed_seconds": elapsed,
            "estimated_remaining_seconds": remaining,
            "message": job.error_message or "En cours...",
        }

    # ============================================================
    # ANNULATION
    # ============================================================

    async def cancel_job(self, job_id: str, user_id: int) -> bool:
        """Annule un job en cours."""
        job = await self.get_job(job_id, user_id)
        if not job:
            return False

        if job.status in (JobStatus.READY, JobStatus.FAILED, JobStatus.CANCELLED):
            logger.warning(f"⚠️ [Orchestration] Job {job_id} déjà terminé")
            return True

        job.status = JobStatus.CANCELLED
        self.db.commit()

        logger.info(f"🚫 [Orchestration] Job {job_id} annulé")
        return True