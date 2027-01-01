# ============================================================
# FICHIER: ia-service/src/services/script/narrator.py
# DESCRIPTION: Génération de la narration (version détaillée)
# ============================================================

import logging

from src.services.llm.qwen import QwenLLM
from src.prompts.narrator_prompts import build_narrator_prompt
from src.services.llm.ollama_client import OllamaClient
logger = logging.getLogger(__name__)


class NarratorService:
    """Génère le texte de narration pour chaque scène"""

    def __init__(self):
        self.llm = OllamaClient()

    async def narrate(
        self,
        concept: str,
        title: str,
        phase: str = "explication",
        level: str = "4ème",
        narration_hint: str = "",
        duration: int = 60,
        language: str = "fr",
    ) -> str:
        """Génère la narration détaillée pour une scène"""
        logger.info(f"✍️ [Narrator] Scène : {title} ({phase})")

        system, user = build_narrator_prompt(
            concept=concept,
            title=title,
            phase=phase,
            level=level,
            narration_hint=narration_hint,
            duration=duration,
            language=language,
        )

        response = await self.llm.generate(
            prompt=f"{system}\n\n{user}",
            temperature=0.7,
            max_new_tokens=min(512, max(100, int(duration * 4.5))),
        )

        narration = (response or "").strip()

        if not narration or len(narration) < 50:
            language_code = language.strip().lower().split("-")[0]
            fallbacks = {
                "fr": (
                    f"Dans cette scène, nous allons voir {concept}. "
                    "Prenons le temps de bien comprendre chaque étape."
                ),
                "en": (
                    f"In this scene, we will study {concept}. "
                    "Let's take the time to understand each step."
                ),
                "ar": (
                    f"في هذا المشهد، سنتناول {concept}. "
                    "لنأخذ الوقت لفهم كل خطوة بوضوح."
                ),
            }
            narration = fallbacks.get(
                language_code,
                fallbacks["fr"],
            )

        logger.info(f"✅ [Narrator] {len(narration)} caractères")
        return narration