# ============================================================
# FICHIER: ia-service/src/api/routes/tts.py
# DESCRIPTION: Synthèse vocale via Edge TTS
# ============================================================

import asyncio
import logging
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from src.api.security import require_internal_service_token

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tts", tags=["TTS"], dependencies=[Depends(require_internal_service_token)])


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    lang: str = "fr"
    voice: Optional[str] = None


DEFAULT_VOICES = {
    "fr": "fr-FR-DeniseNeural",
    "en": "en-US-AriaNeural",
    "ar": "ar-SA-ZariyahNeural",
}


@router.post("/synthesize")
async def synthesize(request: TTSRequest):
    """Génère une narration MP3 temporaire avec Microsoft Edge TTS."""
    text = request.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Le texte à synthétiser est vide.")

    language = request.lang.strip().lower().split("-")[0]
    voice = request.voice or DEFAULT_VOICES.get(language, DEFAULT_VOICES["fr"])

    logger.info(
        "[TTS] Début synthèse : %s caractères, langue=%s, voix=%s",
        len(text),
        language,
        voice,
    )

    try:
        import edge_tts
    except ImportError as exc:
        logger.exception("[TTS] Dépendance edge-tts absente.")
        raise HTTPException(
            status_code=503,
            detail="Le moteur vocal edge-tts n'est pas installé dans l'environnement IA. "
                   "Installez les dépendances de ia-service/requirements.txt puis redémarrez le service.",
        ) from exc

    tmp_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as temp_file:
            tmp_path = Path(temp_file.name)

        communicate = edge_tts.Communicate(text, voice)
        await asyncio.wait_for(communicate.save(str(tmp_path)), timeout=120)

        if not tmp_path.is_file() or tmp_path.stat().st_size < 128:
            raise RuntimeError("Edge TTS n'a produit aucun flux audio MP3 exploitable.")

        audio_bytes = tmp_path.read_bytes()
        if not audio_bytes.startswith(b"ID3") and not audio_bytes.startswith(b"\xff\xfb") and not audio_bytes.startswith(b"\xff\xf3") and not audio_bytes.startswith(b"\xff\xf2"):
            logger.warning("[TTS] Le flux retourné ne commence pas par une signature MP3 connue.")

        logger.info("[TTS] Synthèse terminée : %s octets.", len(audio_bytes))
        return Response(
            content=audio_bytes,
            media_type="audio/mpeg",
            headers={
                "Content-Disposition": 'inline; filename="narration.mp3"',
                "Cache-Control": "no-store",
                "Content-Length": str(len(audio_bytes)),
            },
        )

    except asyncio.TimeoutError as exc:
        logger.exception("[TTS] Délai de synthèse dépassé.")
        raise HTTPException(
            status_code=504,
            detail="Le service de synthèse vocale n'a pas répondu dans le délai imparti. Vérifiez la connexion Internet du service IA.",
        ) from exc
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("[TTS] Échec Edge TTS (%s): %s", type(exc).__name__, exc)
        raise HTTPException(
            status_code=502,
            detail=f"Échec du fournisseur de synthèse vocale ({type(exc).__name__}). Vérifiez la connexion Internet et la disponibilité du service vocal.",
        ) from exc
    finally:
        if tmp_path is not None:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                logger.warning("[TTS] Impossible de supprimer le fichier temporaire %s", tmp_path)
