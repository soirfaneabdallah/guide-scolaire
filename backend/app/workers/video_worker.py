"""Durable database-backed worker for educational video generation.

Run from the backend directory:
    python -m app.workers.video_worker

The API only inserts a PENDING job. This independent process claims jobs with
a conditional database update, refreshes their lease, and recovers abandoned
jobs after a worker crash. Multiple worker processes may safely poll the same
database.
"""

from __future__ import annotations

import asyncio
import logging
import os
import signal
from datetime import datetime, timedelta
from typing import Optional

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.video_job import JobStatus, VideoJob
from app.services.video.job_processor import process_video_job, release_quota_reservation

logger = logging.getLogger("video_worker")

ACTIVE_STATUSES = (
    JobStatus.GENERATING_CODE,
    JobStatus.RENDERING,
    JobStatus.SYNTHESIZING,
    JobStatus.ASSEMBLING,
)


def _recover_abandoned_jobs(stale_seconds: int) -> int:
    """Requeue stale jobs; release quota only when the retry budget is exhausted."""
    now = datetime.utcnow()
    stale_before = now - timedelta(seconds=stale_seconds)
    recovered = 0

    db = SessionLocal()
    try:
        stale_jobs = (
            db.query(VideoJob)
            .filter(
                VideoJob.status.in_(ACTIVE_STATUSES),
                VideoJob.updated_at < stale_before,
            )
            .with_for_update()
            .all()
        )

        for job in stale_jobs:
            max_retries = job.max_retries if job.max_retries is not None else settings.VIDEO_MAX_RETRIES
            retries = job.error_retries or 0
            if retries < max_retries:
                job.error_retries = retries + 1
                job.status = JobStatus.PENDING
                job.progress = 0
                job.started_at = None
                job.error_code = "WORKER_RECOVERED"
                job.error_message = (
                    "Le traitement a été interrompu. La demande a été remise "
                    "dans la file après récupération du worker."
                )
                job.updated_at = now
                recovered += 1
                logger.warning(
                    "Job %s récupéré après interruption (tentative %s/%s).",
                    job.id,
                    job.error_retries,
                    max_retries,
                )
            else:
                job.status = JobStatus.FAILED
                job.error_code = "WORKER_LOST"
                job.error_message = (
                    "Le traitement a été interrompu plusieurs fois. "
                    "La génération doit être relancée."
                )
                job.updated_at = now
                release_quota_reservation(db, job.id)
                logger.error("Job %s échoué : budget de reprise épuisé.", job.id)

        db.commit()
        return recovered
    except Exception:
        db.rollback()
        logger.exception("Erreur pendant la récupération des jobs abandonnés.")
        return 0
    finally:
        db.close()


def _claim_next_job() -> Optional[str]:
    """Atomically claim one eligible pending job for this worker process."""
    now = datetime.utcnow()
    db = SessionLocal()
    try:
        pending_jobs = (
            db.query(VideoJob)
            .filter(VideoJob.status == JobStatus.PENDING)
            .order_by(VideoJob.created_at.asc())
            .limit(50)
            .all()
        )

        for candidate in pending_jobs:
            retries = max(0, int(candidate.error_retries or 0))
            # Brand-new jobs are eligible immediately. Backoff only applies
            # after a worker-recovery attempt.
            if retries > 0:
                backoff_seconds = min(900, 15 * (2 ** retries))
                if candidate.updated_at and candidate.updated_at > now - timedelta(
                    seconds=backoff_seconds
                ):
                    continue

            claimed = (
                db.query(VideoJob)
                .filter(
                    VideoJob.id == candidate.id,
                    VideoJob.status == JobStatus.PENDING,
                )
                .update(
                    {
                        VideoJob.status: JobStatus.GENERATING_CODE,
                        VideoJob.started_at: now,
                        VideoJob.updated_at: now,
                    },
                    synchronize_session=False,
                )
            )
            if claimed == 1:
                db.commit()
                logger.info("Job %s réservé par ce worker.", candidate.id)
                return candidate.id

            db.rollback()

        return None
    except Exception:
        db.rollback()
        logger.exception("Erreur pendant la réservation d'un job vidéo.")
        return None
    finally:
        db.close()


async def _heartbeat(job_id: str, interval_seconds: int) -> None:
    """Keep the database lease fresh while the job is being processed."""
    while True:
        await asyncio.sleep(interval_seconds)
        db = SessionLocal()
        try:
            job = db.query(VideoJob).filter(VideoJob.id == job_id).first()
            if job is None or job.status in (
                JobStatus.READY,
                JobStatus.FAILED,
                JobStatus.CANCELLED,
            ):
                return
            job.updated_at = datetime.utcnow()
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("Heartbeat impossible pour le job %s.", job_id)
        finally:
            db.close()


async def run_worker() -> None:
    poll_seconds = max(1, int(settings.VIDEO_WORKER_POLL_SECONDS))
    heartbeat_seconds = max(10, int(settings.VIDEO_WORKER_HEARTBEAT_SECONDS))
    stale_seconds = max(
        heartbeat_seconds * 3,
        int(settings.VIDEO_WORKER_STALE_SECONDS),
    )

    # Database schema is provisioned by Alembic before API/worker startup.

    logger.info(
        "Worker vidéo démarré (poll=%ss, heartbeat=%ss, lease=%ss).",
        poll_seconds,
        heartbeat_seconds,
        stale_seconds,
    )

    last_recovery = datetime.min
    while True:
        now = datetime.utcnow()
        if (now - last_recovery).total_seconds() >= heartbeat_seconds:
            _recover_abandoned_jobs(stale_seconds)
            last_recovery = now

        job_id = _claim_next_job()
        if job_id is None:
            await asyncio.sleep(poll_seconds)
            continue

        heartbeat_task = asyncio.create_task(_heartbeat(job_id, heartbeat_seconds))
        try:
            await process_video_job(job_id)
        except asyncio.CancelledError:
            logger.warning("Arrêt demandé pendant le job %s.", job_id)
            raise
        except Exception:
            logger.exception("Erreur non interceptée pendant le job %s.", job_id)
        finally:
            heartbeat_task.cancel()
            try:
                await heartbeat_task
            except asyncio.CancelledError:
                pass



async def run_worker_supervised() -> None:
    """Restart the queue consumer after unexpected process-local exceptions."""
    retry_delay = 5
    while True:
        try:
            await run_worker()
            return
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception(
                "Le worker vidéo s'est arrêté de manière inattendue; "
                "redémarrage dans %s secondes.",
                retry_delay,
            )
            await asyncio.sleep(retry_delay)
            retry_delay = min(60, retry_delay * 2)


def main() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    stop_event = asyncio.Event()

    def request_shutdown(*_args) -> None:
        loop.call_soon_threadsafe(stop_event.set)

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, request_shutdown)
        except (ValueError, OSError):
            pass

    worker_task = loop.create_task(run_worker_supervised())
    try:
        loop.run_until_complete(stop_event.wait())
    except KeyboardInterrupt:
        pass
    finally:
        worker_task.cancel()
        try:
            loop.run_until_complete(worker_task)
        except asyncio.CancelledError:
            pass
        loop.close()
        logger.info("Worker vidéo arrêté.")


if __name__ == "__main__":
    main()
