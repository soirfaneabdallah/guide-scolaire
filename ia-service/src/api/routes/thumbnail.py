# ============================================================
# FICHIER: ia-service/src/api/routes/thumbnail.py
# DESCRIPTION: Génération de miniatures de vidéos
# ============================================================

import logging
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from pydantic import BaseModel

from src.services.thumbnail.generator import ThumbnailGenerator
from src.api.security import require_internal_service_token

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/thumbnail", tags=["Thumbnail"], dependencies=[Depends(require_internal_service_token)])


class ThumbnailRequest(BaseModel):
    title: str
    subject: str = "Général"
    concept: str = ""


def _cleanup_file(path: str):
    """Supprime un fichier temporaire."""
    try:
        p = Path(path)
        if p.exists():
            p.unlink()
            logger.info(f"🧹 [Thumbnail] Temp supprimé : {path}")
    except Exception as e:
        logger.warning(f"⚠️ [Thumbnail] Nettoyage échoué : {e}")


@router.post("/generate")
async def generate_thumbnail(request: ThumbnailRequest):
    """
    Génère une miniature (PNG) pour une vidéo pédagogique.

    Le fichier temporaire est supprimé APRÈS l'envoi de la réponse
    (via BackgroundTask de Starlette).
    """
    logger.info(f"🖼️ [Thumbnail] Demande pour '{request.title}'")

    if not request.title.strip():
        raise HTTPException(400, detail="Titre vide")

    # Créer un fichier temporaire PERSISTANT
    tmp_file = tempfile.NamedTemporaryFile(
        suffix=".png",
        delete=False,        # ← On gère la suppression nous-mêmes
    )
    output_path = tmp_file.name
    tmp_file.close()

    try:
        # Générer la miniature
        generator = ThumbnailGenerator()
        success = await generator.generate_thumbnail(
            title=request.title,
            subject=request.subject,
            concept=request.concept or request.title,
            output_path=output_path,
        )

        if not success:
            _cleanup_file(output_path)
            raise HTTPException(500, detail="Échec de génération")

        if not Path(output_path).exists():
            raise HTTPException(500, detail="Fichier non créé")

        size = Path(output_path).stat().st_size
        if size == 0:
            _cleanup_file(output_path)
            raise HTTPException(500, detail="Fichier vide")

        logger.info(f"✅ [Thumbnail] Envoi du PNG ({size / 1024:.1f} Ko)")

        # ✅ FileResponse avec BackgroundTask pour le nettoyage APRÈS l'envoi
        return FileResponse(
            path=output_path,
            media_type="image/png",
            filename="thumbnail.png",
            background=BackgroundTask(_cleanup_file, output_path),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"❌ [Thumbnail] Erreur : {type(e).__name__}: {e}")
        _cleanup_file(output_path)
        raise HTTPException(500, detail=f"Erreur : {type(e).__name__}")