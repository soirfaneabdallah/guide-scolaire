# ============================================================
# FICHIER: ia-service/src/services/llm/ollama_client.py
# DESCRIPTION: Client Ollama (rapide, local, gratuit)
# ============================================================

import logging
import os
from typing import Optional

import httpx

logger = logging.getLogger(__name__)


class OllamaClient:
    """
    Client pour Ollama (http://localhost:11434).

    ⚡ Beaucoup plus rapide que transformers sur CPU.
    ✅ Aucun rechargement de modèle entre les appels.
    ✅ Supporte plusieurs modèles (qwen2.5, mistral, llama3.1...).
    """

    BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b")

    # ============================================================
    # MÉTHODE PRINCIPALE : complete()
    # ============================================================

    async def complete(
        self,
        system: str,
        user: str,
        max_tokens: int = 512,
        temperature: float = 0.3,
    ) -> Optional[str]:
        """
        Appelle Ollama et retourne la réponse texte.

        Args:
            system: Prompt système (rôle)
            user: Prompt utilisateur (question)
            max_tokens: Nombre max de tokens générés
            temperature: Créativité (0 = déterministe)

        Returns:
            La réponse texte, ou None en cas d'échec.
        """
        timeout = httpx.Timeout(300.0, connect=10.0, pool=10.0)\n        async with httpx.AsyncClient(timeout=timeout) as client:
            try:
                resp = await client.post(
                    f"{self.BASE_URL}/api/chat",
                    json={
                        "model": self.MODEL,
                        "messages": [
                            {"role": "system", "content": system},
                            {"role": "user", "content": user},
                        ],
                        "stream": False,
                        "options": {
                            "temperature": temperature,
                            "num_predict": max_tokens,
                        },
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                content = data.get("message", {}).get("content", "")
                if content:
                    logger.info(
                        f"✅ [Ollama] Réponse ({len(content)} car., "
                        f"modèle={self.MODEL})"
                    )
                return content or None

            except httpx.ConnectError:
                logger.error(
                    "Ollama indisponible à %s. Vérifiez le service et son URL.",
                    self.BASE_URL,
                )
                return None
            except httpx.HTTPStatusError as e:
                logger.error(
                    "Ollama HTTP %s: %s",
                    e.response.status_code,
                    (e.response.text or "")[:300],
                )
                return None
            except Exception as e:
                logger.error(f"❌ [Ollama] Erreur: {type(e).__name__}: {e}")
                return None

    # ============================================================
    # MÉTHODE DE COMPATIBILITÉ : generate()
    # ============================================================
    # Alias pour permettre le remplacement direct de QwenLLM
    # par OllamaClient sans modifier planner.py, narrator.py, coder.py.

    async def generate(
        self,
        prompt: str,
        max_new_tokens: int = 512,
        system_message: Optional[str] = None,
        **kwargs,
    ) -> Optional[str]:
        """
        Méthode de compatibilité avec l'API QwenLLM.

        Permet de remplacer QwenLLM par OllamaClient sans changer le code
        appelant (planner.py, narrator.py, coder.py).

        Args:
            prompt: Le prompt utilisateur
            max_new_tokens: Nombre max de tokens générés
            system_message: Prompt système optionnel
            **kwargs: Ignorés (pour compatibilité)

        Returns:
            La réponse texte, ou None en cas d'échec.
        """
        default_system = (
            "Tu es un assistant pédagogique pour des élèves comoriens "
            "de collège et lycée. Réponds TOUJOURS en français, de manière "
            "claire, simple et bienveillante. Tutoie l'élève."
        )

        return await self.complete(
            system=system_message or default_system,
            user=prompt,
            max_tokens=max_new_tokens,
            temperature=float(kwargs.get("temperature", 0.3)),
        )

    # ============================================================
    # HEALTH CHECK
    # ============================================================

    async def check_health(self) -> bool:
        """Vérifie qu'Ollama est accessible et que le modèle existe."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                resp = await client.get(f"{self.BASE_URL}/api/tags")
                resp.raise_for_status()
                models = [m["name"] for m in resp.json().get("models", [])]
                if self.MODEL not in models:
                    logger.warning(
                        f"⚠️ [Ollama] Modèle '{self.MODEL}' non installé. "
                        f"Installe-le : ollama pull {self.MODEL}"
                    )
                    return False
                logger.info("Modèle Ollama '%s' prêt.", self.MODEL)
                return True
            except Exception as e:
                logger.error(f"❌ [Ollama] Health check échoué: {e}")
                return False