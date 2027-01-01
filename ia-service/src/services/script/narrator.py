# ============================================================
# FICHIER: ia-service/src/services/script/narrator.py
# DESCRIPTION: Génération contrôlée des narrations pédagogiques
# ============================================================

import logging

from src.prompts.narrator_prompts import build_narrator_prompt
from src.services.llm.ollama_client import OllamaClient

logger = logging.getLogger(__name__)


class NarratorService:
    """Produit une narration exploitable ou fait échouer explicitement la scène."""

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
        logger.info("Narration de la scène : %s (%s, %ss).", title, phase, duration)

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
            temperature=0.25,
            max_new_tokens=min(900, max(120, int(duration * 3.2))),
        )

        narration = (response or "").strip()
        if len(narration) < 80:
            logger.error(
                "Narration insuffisante pour la scène '%s' (%s caractères).",
                title,
                len(narration),
            )
            raise RuntimeError(
                f"La narration de la scène « {title} » n'a pas été produite correctement."
            )

        if len(narration) > 10000:
            narration = narration[:10000].rsplit(" ", 1)[0].strip()

        return narration
