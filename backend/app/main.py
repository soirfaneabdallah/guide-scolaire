# backend/app/main.py

import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
import httpx

from .core.config import settings
from .core.security_middleware import SecurityHeadersAndRateLimitMiddleware
from .core.database import SessionLocal, engine, Base
from .core.paths import UPLOADS_DIR, COVERS_DIR, THUMBNAILS_DIR
from .api.v1.routes.auth import router as auth_router
from .api.v1.routes.chat import router as chat_router
from .api.v1.routes.subjects import router as subjects_router
from .api.v1.routes.books import router as books_router
from .api.v1.routes.agent import router as agent_router
from .api.v1.routes.videos import router as videos_router
from .api.v1.routes.video_comments import router as video_comments_router
from .api.v1.routes.exercises import router as exercises_router
from .repositories.subject_repository import SubjectRepository
from .models import *  # noqa: F401,F403

logger = logging.getLogger(__name__)

# Refuser les paramètres de démonstration en production.
if settings.ENVIRONMENT.lower() == "production":
    if settings.DEBUG:
        raise RuntimeError("DEBUG doit être désactivé en production.")
    if not settings.DATABASE_URL.lower().startswith(("postgresql://", "postgresql+psycopg2://")):
        raise RuntimeError("Une base PostgreSQL est requise en production.")
    if not settings.BASE_URL.lower().startswith("https://"):
        raise RuntimeError("BASE_URL doit utiliser HTTPS en production.")
    if len(settings.SECRET_KEY) < 32 or settings.SECRET_KEY == "DEV_ONLY_CHANGE_ME_WITH_A_RANDOM_SECRET":
        raise RuntimeError("SECRET_KEY doit être une valeur aléatoire d'au moins 32 caractères en production.")
    if len(settings.IA_SERVICE_INTERNAL_TOKEN) < 32:
        raise RuntimeError("IA_SERVICE_INTERNAL_TOKEN doit contenir au moins 32 caractères en production.")
    if "*" in settings.ALLOWED_ORIGINS:
        raise RuntimeError("ALLOWED_ORIGINS ne doit pas contenir '*' en production.")
    if settings.ALGORITHM != "HS256":
        raise RuntimeError("Seul HS256 est autorisé pour les jetons JWT.")
    if not settings.FRONTEND_URL.lower().startswith("https://"):
        raise RuntimeError("FRONTEND_URL doit utiliser HTTPS en production.")
    if not settings.SMTP_HOST or not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        raise RuntimeError("La configuration SMTP doit être complète en production.")
    if any(not origin.lower().startswith("https://") for origin in settings.ALLOWED_ORIGINS):
        raise RuntimeError("Toutes les origines CORS de production doivent utiliser HTTPS.")



# ============================================================
# CRÉATION DES DOSSIERS
# ============================================================

os.makedirs("uploads/covers", exist_ok=True)
os.makedirs("uploads/pdfs", exist_ok=True)

# En développement local, création des tables manquantes pour faciliter le
# premier lancement. En production, le schéma est exclusivement géré par Alembic.
if settings.ENVIRONMENT.lower() == "production" and settings.AUTO_CREATE_SCHEMA:
    raise RuntimeError(
        "AUTO_CREATE_SCHEMA doit être désactivé en production. "
        "Exécutez 'alembic upgrade head' avant de démarrer l'API."
    )
if settings.AUTO_CREATE_SCHEMA:
    Base.metadata.create_all(bind=engine)
else:
    logger.info("Création automatique du schéma désactivée; Alembic gère la base.")


# ============================================================
# JOB DE FOND : CLEANUP DU CACHE VIDÉO
# ============================================================

async def _cleanup_video_cache_periodically():
    """
    Nettoie uniquement l'ancien cache temporaire de rendu (TTL d'une heure).

    Les MP4 définitifs sont stockés dans storage/videos et ne sont pas
    supprimés par ce nettoyage : le streaming les sert directement.
    """
    # Import local pour éviter les imports circulaires au démarrage
    from .services.video.stream_renderer import StreamRenderer

    while True:
        try:
            removed = StreamRenderer.cleanup_cache()
            if removed > 0:
                logger.info(f"🧹 [Cache] {removed} fichier(s) supprimé(s)")
        except Exception as e:
            logger.error(f"❌ [Cache] Erreur cleanup: {e}", exc_info=True)

        # Toutes les 30 minutes
        await asyncio.sleep(1800)


# ============================================================
# LIFESPAN (démarrage + arrêt propres)
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Gère le cycle de vie de l'application :
    - Démarrage : init des matières + lancement du cleanup
    - Arrêt : annulation propre du cleanup
    """
    # ---------- DÉMARRAGE ----------
    logger.info("🚀 Démarrage du backend")

    # 1. Initialiser les matières par défaut
    db = SessionLocal()
    try:
        repo = SubjectRepository(db)
        repo.init_default_subjects()
        logger.info("✅ Matières par défaut initialisées")
    except Exception as e:
        logger.error(f"❌ Erreur init matières: {e}", exc_info=True)
    finally:
        db.close()

    # 2. Lancer le nettoyage périodique du cache temporaire.
    cleanup_task = asyncio.create_task(_cleanup_video_cache_periodically())
    logger.info("🧹 Nettoyage du cache temporaire démarré.")

    # 3. Consommer la file persistante dans le même conteneur que l'API.
    # Cela garantit que le worker et le serveur de streaming voient le même
    # stockage local. Les jobs restent durables en base et sont récupérés
    # après un redémarrage.
    video_worker_task = None
    if settings.VIDEO_WORKER_ENABLED:
        from .workers.video_worker import run_worker_supervised

        video_worker_task = asyncio.create_task(
            run_worker_supervised(),
            name="durable-video-worker",
        )
        logger.info("🎬 Worker vidéo durable démarré dans le processus backend.")

    yield

    # ---------- ARRÊT ----------
    logger.info("🛑 Arrêt du backend")

    tasks = [cleanup_task]
    if video_worker_task is not None:
        tasks.append(video_worker_task)
    for task in tasks:
        task.cancel()
    for task in tasks:
        try:
            await task
        except asyncio.CancelledError:
            pass

    logger.info("✅ Arrêt propre terminé")


# ============================================================
# APPLICATION FASTAPI
# ============================================================

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
    docs_url=None if settings.ENVIRONMENT.lower() == "production" else "/docs",
    redoc_url=None if settings.ENVIRONMENT.lower() == "production" else "/redoc",
    openapi_url=None if settings.ENVIRONMENT.lower() == "production" else "/openapi.json",
    lifespan=lifespan,
)


app.add_middleware(SecurityHeadersAndRateLimitMiddleware)

# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "Range"],
    max_age=600,
    expose_headers=["Content-Range", "Accept-Ranges", "Content-Length"],
)


# ============================================================
# FICHIERS STATIQUES
# ============================================================

# Only public visual assets are served statically. PDFs live in private storage
# and are delivered by the authenticated /books/{id}/file endpoint.
app.mount(
    "/uploads/covers",
    StaticFiles(directory=str(COVERS_DIR)),
    name="book-covers",
)
app.mount(
    "/uploads/thumbnails",
    StaticFiles(directory=str(THUMBNAILS_DIR)),
    name="video-thumbnails",
)


# ============================================================
# ROUTES
# ============================================================

app.include_router(auth_router, prefix="/api/v1")
app.include_router(chat_router, prefix="/api/v1")
app.include_router(subjects_router, prefix="/api/v1")
app.include_router(books_router, prefix="/api/v1")
app.include_router(agent_router, prefix="/api/v1", tags=["Agent"])
app.include_router(videos_router, prefix="/api/v1", tags=["Videos"])
app.include_router(video_comments_router, prefix="/api/v1", tags=["Video Comments"])
app.include_router(exercises_router, prefix="/api/v1", tags=["Exercices pédagogiques"])

# ============================================================
# ENDPOINTS DE BASE
# ============================================================

@app.get("/")
def root():
    return {
        "message": f"Bienvenue sur {settings.APP_NAME}",
        "version": settings.APP_VERSION,
        "docs": "/docs",
    }


@app.get("/health")
def health():
    """Liveness probe: confirms only that the API process is alive."""
    return {"status": "ok", "service": settings.APP_NAME}


@app.get("/ready")
async def ready():
    """Readiness probe for database, persistent media storage and tutor service."""
    checks = {
        "database": "not_checked",
        "media_storage": "not_checked",
        "ai_service": "not_checked",
    }
    errors = {}

    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:
        checks["database"] = "error"
        errors["database"] = type(exc).__name__
    finally:
        db.close()

    try:
        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        from .core.paths import VIDEO_STORAGE_DIR
        VIDEO_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
        probe = VIDEO_STORAGE_DIR / ".readiness-probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        checks["media_storage"] = "ok"
    except Exception as exc:
        checks["media_storage"] = "error"
        errors["media_storage"] = type(exc).__name__

    try:
        timeout = httpx.Timeout(5.0, connect=2.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(
                f"{'http://' + settings.IA_SERVICE_HOSTPORT if settings.IA_SERVICE_HOSTPORT else settings.IA_SERVICE_URL.rstrip('/')}/ready",
                headers={"X-IA-Service-Token": settings.IA_SERVICE_INTERNAL_TOKEN},
            )
            response.raise_for_status()
        checks["ai_service"] = "ok"
    except Exception as exc:
        checks["ai_service"] = "error"
        errors["ai_service"] = type(exc).__name__

    if not all(value == "ok" for value in checks.values()):
        from fastapi import HTTPException
        raise HTTPException(
            status_code=503,
            detail={
                "status": "not_ready",
                "checks": checks,
                "errors": errors,
            },
        )

    return {"status": "ready", "checks": checks}