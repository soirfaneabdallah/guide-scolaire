# ============================================================
# FICHIER: backend/app/services/ia_client.py
# DESCRIPTION: Client pour communiquer avec le service IA
# ============================================================

import httpx
import logging
from typing import Dict, Any, Optional, List

from ..core.config import settings

INTERNAL_IA_HEADERS = {"X-IA-Service-Token": settings.IA_SERVICE_INTERNAL_TOKEN}

logger = logging.getLogger(__name__)


class IAServiceUnavailable(RuntimeError):
    """The configured pedagogical model did not return a real answer."""


class IAClient:
    """
    Client pour communiquer avec le service IA (ia-service).
    Gère les appels HTTP vers l'API du service IA.
    """
    
    def __init__(self, base_url: Optional[str] = None):
        private_hostport = settings.IA_SERVICE_HOSTPORT
        self.base_url = base_url or (
            f"http://{private_hostport}".rstrip("/")
            if private_hostport
            else settings.IA_SERVICE_URL.rstrip("/")
        )
        self.timeout = 180.0  # 3 minutes pour le modèle
        logger.info(f"🔗 IA Client connecté à: {self.base_url}")
    
    async def ask(
        self,
        question: str,
        level: str = "3ème",
        subject: Optional[str] = None,
        history: Optional[List[Dict[str, str]]] = None,
        session_id: Optional[str] = None,
        turn_number: int = 1,
    ) -> Dict[str, Any]:
        """Ask the configured IA service; failures are never disguised as answers."""
        payload: Dict[str, Any] = {
            "question": question,
            "level": level,
            "turn_number": turn_number,
            "history": history or [],
        }
        if subject:
            payload["subject"] = subject
        if session_id:
            payload["session_id"] = session_id

        url = f"{self.base_url}/api/ask"
        logger.info(
            "IA request: subject=%s level=%s history_messages=%s question_chars=%s",
            subject or "général",
            level,
            len(history or []),
            len(question),
        )

        try:
            timeout = httpx.Timeout(self.timeout, connect=8.0, pool=8.0)
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(url, json=payload, headers=INTERNAL_IA_HEADERS)
                response.raise_for_status()
                data = response.json()

            if not isinstance(data, dict):
                raise IAServiceUnavailable("Réponse IA mal formée.")
            answer = data.get("response") or data.get("answer")
            if not isinstance(answer, str) or not answer.strip():
                raise IAServiceUnavailable("Le modèle IA a renvoyé une réponse vide.")
            if data.get("fallback") or data.get("error"):
                raise IAServiceUnavailable(
                    "Le service IA a signalé une réponse de secours ou une erreur."
                )

            return data

        except IAServiceUnavailable:
            raise
        except httpx.TimeoutException as exc:
            logger.warning("Délai dépassé pendant l'appel au service IA.")
            raise IAServiceUnavailable(
                "Le tuteur pédagogique met trop de temps à répondre."
            ) from exc
        except httpx.ConnectError as exc:
            logger.warning("Connexion au service IA impossible (%s).", self.base_url)
            raise IAServiceUnavailable(
                "Le service du tuteur pédagogique est indisponible."
            ) from exc
        except httpx.HTTPStatusError as exc:
            logger.error(
                "Service IA HTTP %s: %s",
                exc.response.status_code,
                (exc.response.text or "")[:500],
            )
            raise IAServiceUnavailable(
                "Le service du tuteur pédagogique a refusé la demande."
            ) from exc
        except (ValueError, TypeError) as exc:
            logger.exception("Réponse du service IA invalide.")
            raise IAServiceUnavailable(
                "Le service du tuteur pédagogique a renvoyé des données invalides."
            ) from exc
        except Exception as exc:
            logger.exception("Erreur inattendue du client IA.")
            raise IAServiceUnavailable(
                "Une erreur technique empêche le tuteur de répondre."
            ) from exc

    async def video_prompt(
        self,
        concept: str,
        level: str = "3ème",
        subject: Optional[str] = None,
        duration_sec: int = 90,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """Build a video prompt via the IA service without a fabricated fallback."""
        url = f"{self.base_url}/api/video_prompt"
        payload = {
            "concept": concept,
            "level": level,
            "duration_sec": duration_sec,
            "history": history or [],
        }
        if subject:
            payload["subject"] = subject

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, json=payload, headers=INTERNAL_IA_HEADERS)
                response.raise_for_status()
                data = response.json()
            if not isinstance(data, dict) or not data.get("system_prompt") or not data.get("user_prompt"):
                raise IAServiceUnavailable("Le service IA n'a pas construit de prompt vidéo valide.")
            return data
        except IAServiceUnavailable:
            raise
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            logger.exception("Impossible de préparer le prompt vidéo.")
            raise IAServiceUnavailable(
                "Le service de préparation vidéo est momentanément indisponible."
            ) from exc

    async def get_status(self) -> Dict[str, Any]:
        """
        Récupère le statut du service IA.
        """
        url = f"{self.base_url}/api/status"
        
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(url, headers=INTERNAL_IA_HEADERS)
                
                if response.status_code != 200:
                    return {"status": "error", "detail": "Service IA non disponible"}
                
                return response.json()
                
        except Exception as e:
            logger.error(f"❌ Erreur status: {str(e)}")
            return {"status": "error", "detail": str(e)}
    
    async def check_health(self) -> Dict[str, Any]:
        """
        Vérifie la santé du service IA.
        """
        url = f"{self.base_url}/health"
        
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(url, headers=INTERNAL_IA_HEADERS)
                
                if response.status_code != 200:
                    return {"status": "error", "detail": "Service IA non disponible"}
                
                return response.json()
                
        except Exception as e:
            logger.error(f"❌ Erreur health: {str(e)}")
            return {"status": "error", "detail": str(e)}