# ============================================================
# FICHIER: ia-service/src/services/llm/ollama_client.py
# DESCRIPTION: Client multi-fournisseur pour les modèles de langage
# ============================================================

import logging
import os
from typing import Any, Optional

import httpx

logger = logging.getLogger(__name__)


class OllamaClient:
    """Client compatible Ollama local et API Chat Completions distante.

    Le nom historique de classe est conservé pour ne pas casser les services
    Planner/Narrator/Coder. Le fournisseur réel est choisi par AI_PROVIDER.
    """

    PROVIDER = os.getenv("AI_PROVIDER", "ollama").strip().lower()
    BASE_URL = os.getenv(
        "OLLAMA_BASE_URL",
        "http://127.0.0.1:11434",
    ).rstrip("/")
    MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b")

    OPENAI_BASE_URL = os.getenv(
        "OPENAI_BASE_URL",
        "https://api.openai.com/v1",
    ).rstrip("/")
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    def __init__(self):
        provider = self.PROVIDER
        if provider not in {"ollama", "openai", "openai-compatible"}:
            raise ValueError(
                "AI_PROVIDER doit être 'ollama', 'openai' ou 'openai-compatible'."
            )
        if provider in {"openai", "openai-compatible"} and not self.OPENAI_API_KEY:
            raise ValueError(
                "OPENAI_API_KEY est obligatoire lorsque AI_PROVIDER utilise OpenAI."
            )

    @property
    def active_model(self) -> str:
        if self.PROVIDER == "ollama":
            return self.MODEL
        return self.OPENAI_MODEL

    async def complete(
        self,
        system: str,
        user: str,
        max_tokens: int = 512,
        temperature: float = 0.3,
    ) -> Optional[str]:
        """Generate one completion; model/provider failures are never hidden."""
        timeout = httpx.Timeout(360.0, connect=12.0, pool=12.0)
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                if self.PROVIDER == "ollama":
                    response = await client.post(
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
                    response.raise_for_status()
                    payload = response.json()
                    content = payload.get("message", {}).get("content")
                else:
                    response = await client.post(
                        f"{self.OPENAI_BASE_URL}/chat/completions",
                        headers={
                            "Authorization": f"Bearer {self.OPENAI_API_KEY}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": self.OPENAI_MODEL,
                            "messages": [
                                {"role": "system", "content": system},
                                {"role": "user", "content": user},
                            ],
                            "temperature": temperature,
                            "max_tokens": max_tokens,
                        },
                    )
                    response.raise_for_status()
                    payload = response.json()
                    choices = payload.get("choices") or []
                    content = (
                        choices[0].get("message", {}).get("content")
                        if choices and isinstance(choices[0], dict)
                        else None
                    )
                    if isinstance(content, list):
                        content = "".join(
                            item.get("text", "")
                            for item in content
                            if isinstance(item, dict)
                        )

            if not isinstance(content, str) or not content.strip():
                logger.error(
                    "Le fournisseur IA %s (%s) a retourné une réponse vide.",
                    self.PROVIDER,
                    self.active_model,
                )
                return None

            logger.info(
                "Réponse IA obtenue : provider=%s model=%s chars=%s",
                self.PROVIDER,
                self.active_model,
                len(content),
            )
            return content.strip()

        except httpx.TimeoutException:
            logger.error(
                "Délai dépassé pendant l'appel au fournisseur IA %s.",
                self.PROVIDER,
            )
            return None
        except httpx.ConnectError:
            endpoint = self.BASE_URL if self.PROVIDER == "ollama" else self.OPENAI_BASE_URL
            logger.error("Fournisseur IA inaccessible : %s", endpoint)
            return None
        except httpx.HTTPStatusError as exc:
            logger.error(
                "Fournisseur IA HTTP %s: %s",
                exc.response.status_code,
                (exc.response.text or "")[:1000],
            )
            return None
        except (ValueError, TypeError) as exc:
            logger.exception("Réponse IA invalide : %s", exc)
            return None
        except Exception:
            logger.exception("Erreur inattendue pendant l'appel au fournisseur IA.")
            return None

    async def generate(
        self,
        prompt: str,
        max_new_tokens: int = 512,
        system_message: Optional[str] = None,
        **kwargs: Any,
    ) -> Optional[str]:
        """Compatibility wrapper for the former QwenLLM API."""
        default_system = (
            "Tu es un tuteur pédagogique pour des élèves comoriens du collège "
            "et du lycée. Réponds en français, avec rigueur, clarté et bienveillance. "
            "Adapte le vocabulaire au niveau indiqué. Ne fabrique ni donnée, ni source, "
            "ni résultat. Explique le raisonnement plutôt que de seulement donner la réponse."
        )
        try:
            temperature = float(kwargs.get("temperature", 0.3))
        except (TypeError, ValueError):
            temperature = 0.3

        return await self.complete(
            system=system_message or default_system,
            user=prompt,
            max_tokens=max_new_tokens,
            temperature=max(0.0, min(2.0, temperature)),
        )

    async def check_health(self) -> bool:
        """Check availability and model presence without exposing credentials."""
        timeout = httpx.Timeout(10.0, connect=5.0)
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                if self.PROVIDER == "ollama":
                    response = await client.get(f"{self.BASE_URL}/api/tags")
                    response.raise_for_status()
                    models = [
                        model.get("name")
                        for model in response.json().get("models", [])
                        if isinstance(model, dict)
                    ]
                    is_ready = self.MODEL in models
                    if not is_ready:
                        logger.warning(
                            "Modèle Ollama '%s' absent. Modèles installés : %s",
                            self.MODEL,
                            ", ".join(value for value in models if value) or "(aucun)",
                        )
                    return is_ready

                response = await client.get(
                    f"{self.OPENAI_BASE_URL}/models",
                    headers={"Authorization": f"Bearer {self.OPENAI_API_KEY}"},
                )
                response.raise_for_status()
                models = {
                    item.get("id")
                    for item in response.json().get("data", [])
                    if isinstance(item, dict)
                }
                # Some OpenAI-compatible providers do not expose every deployed
                # model through /models. A successful authenticated request is
                # enough to report provider health; completion validates model use.
                return self.OPENAI_MODEL in models or bool(models)

        except Exception as exc:
            logger.warning(
                "Health check IA échoué (provider=%s): %s",
                self.PROVIDER,
                type(exc).__name__,
            )
            return False
