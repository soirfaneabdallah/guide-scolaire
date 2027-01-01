# ============================================================
# FICHIER: ia-service/src/services/script/planner.py
# DESCRIPTION: Planification structurée de cours vidéo
# ============================================================

import json
import logging
import re
from typing import Any

from src.prompts.planner_prompts import build_planner_prompt
from src.services.llm.ollama_client import OllamaClient

logger = logging.getLogger(__name__)


class PlannerService:
    """Construit un plan de cours et rejette les plans incomplets ou mal formés."""

    def __init__(self):
        self.llm = OllamaClient()

    async def plan(
        self,
        prompt: str,
        subject: str = "Général",
        level: str = "4ème",
        language: str = "fr",
        target_duration: int = 180,
        n_scenes: int = 4,
    ) -> dict[str, Any]:
        duration = max(30, min(600, int(target_duration)))
        requested_scenes = max(1, min(15, int(n_scenes)))
        logger.info(
            "Planification pédagogique : matière=%s, niveau=%s, durée=%ss, scènes=%s",
            subject,
            level,
            duration,
            requested_scenes,
        )

        system, user = build_planner_prompt(
            prompt=prompt,
            subject=subject,
            level=level,
            language=language,
            target_duration=duration,
            n_scenes=requested_scenes,
        )
        response = await self.llm.generate(
            prompt=f"{system}\n\n{user}",
            temperature=0.25,
            max_new_tokens=2048,
        )
        plan = self._parse_json(response)

        if not plan:
            raise RuntimeError("Le modèle n'a pas produit un plan de cours JSON valide.")

        raw_scenes = plan.get("scenes")
        if not isinstance(raw_scenes, list):
            raise RuntimeError("Le plan pédagogique ne contient pas de liste de scènes.")

        scenes = []
        for item in raw_scenes[:requested_scenes]:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "").strip()
            concept = str(item.get("concept") or "").strip()
            hint = str(item.get("narration_hint") or "").strip()
            if not title or not concept or not hint:
                continue
            scenes.append({
                "order": len(scenes) + 1,
                "phase": str(item.get("phase") or self._guess_phase(
                    len(scenes) + 1,
                    requested_scenes,
                )).strip(),
                "title": title[:180],
                "concept": concept[:1500],
                "narration_hint": hint[:2500],
            })

        minimum_scenes = max(1, (requested_scenes + 1) // 2)
        if len(scenes) < minimum_scenes:
            raise RuntimeError(
                f"Plan pédagogique insuffisant : {len(scenes)} scène(s) valide(s), "
                f"{minimum_scenes} minimum attendu(s)."
            )

        title = str(plan.get("title") or prompt).strip()[:180]
        description = str(plan.get("description") or "").strip()[:1200]
        objectives = plan.get("learning_objectives")
        prerequisites = plan.get("prerequisites")

        result = {
            "title": title,
            "description": description,
            "scenes": scenes,
            "learning_objectives": [
                str(value).strip()[:400]
                for value in objectives
                if isinstance(value, str) and value.strip()
            ][:8] if isinstance(objectives, list) else [],
            "prerequisites": [
                str(value).strip()[:300]
                for value in prerequisites
                if isinstance(value, str) and value.strip()
            ][:8] if isinstance(prerequisites, list) else [],
        }
        logger.info("Plan pédagogique validé : %s scène(s).", len(scenes))
        return result

    @staticmethod
    def _guess_phase(order: int, total: int) -> str:
        ratio = order / max(1, total)
        if ratio <= 0.15:
            return "introduction"
        if ratio <= 0.3:
            return "definition"
        if ratio <= 0.55:
            return "explication"
        if ratio <= 0.75:
            return "exemple"
        if ratio <= 0.9:
            return "exercice"
        return "recapitulatif"

    @staticmethod
    def _parse_json(text: str | None) -> dict[str, Any]:
        """Extract the first complete JSON object, including fenced responses."""
        if not text:
            return {}
        decoder = json.JSONDecoder()
        for match in re.finditer(r"\{", text):
            try:
                value, _ = decoder.raw_decode(text[match.start():])
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict) and isinstance(value.get("scenes"), list):
                return value
        logger.warning("La sortie du modèle ne contient pas de plan JSON valide.")
        return {}
