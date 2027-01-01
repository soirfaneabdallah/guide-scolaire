# ============================================================
# FICHIER: ia-service/src/main.py
# DESCRIPTION: Serveur FastAPI pour le service IA
# ============================================================

import logging
import os
from fastapi import Depends, FastAPI, HTTPException

from src.services.llm.ollama_client import OllamaClient
from src.api.security import require_internal_service_token

from .api.routes import router
from src.api.routes import tts as tts_routes
from src.api.routes import manim_render as manim_routes
from src.api.routes import script as script_routes
from src.api.routes import thumbnail as thumbnail_routes

# ============================================================
# LOGS
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ============================================================
# APPLICATION FASTAPI
# ============================================================

app = FastAPI(
    title="E-learningAI",
    description="Service d'IA pour l'assistant pédagogique",
    version="1.0.0",
)


# ============================================================
# CORS
# ============================================================


# ============================================================
# ROUTES
# ============================================================
# ⚠️ Le prefix /api/script est déjà porté par script_routes.router
# Ne PAS le remettre ici (sinon double prefix).

app.include_router(router, prefix="/api")
app.include_router(tts_routes.router)
app.include_router(manim_routes.router)
app.include_router(script_routes.router)  # ← prefix /api/script dans le router
app.include_router(thumbnail_routes.router)

# ============================================================
# ENDPOINTS DE BASE
# ============================================================

@app.get("/")
async def root():
    return {
        "service": "E-learningAI - Service IA",
        "status": "running",
        "endpoints": {
            "ask": "/api/ask",
            "video_prompt": "/api/video_prompt",
            "script_generate": "/api/script/generate",
            "script_answer": "/api/script/answer",
            "tts": "/api/tts/synthesize",
            "manim": "/api/manim/render",
            "health": "/health",
            "docs": "/docs",
            "thumbnail": "/api/thumbnail/generate"
        }
    }


@app.get("/health")
async def health():
    """Liveness probe: the IA process is running."""
    return {"status": "ok", "service": "ia-service"}


@app.get("/ready")
async def ready(_: None = Depends(require_internal_service_token)):
    """Readiness probe: internal auth is configured and the selected model exists."""
    if len(os.getenv("IA_SERVICE_INTERNAL_TOKEN", "").strip()) < 32:
        raise HTTPException(
            status_code=503,
            detail="Le jeton interne du service IA n'est pas configuré.",
        )

    model_client = OllamaClient()
    if not await model_client.check_health():
        raise HTTPException(
            status_code=503,
            detail="Le fournisseur IA ou le modèle configuré n'est pas prêt.",
        )

    return {
        "status": "ready",
        "provider": model_client.PROVIDER,
        "model": model_client.active_model,
    }


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "src.main:app",
        host=os.getenv("API_HOST", "127.0.0.1"),
        port=int(os.getenv("API_PORT", "8002")),
        reload=os.getenv("ENVIRONMENT", "development").lower() == "development",
    )