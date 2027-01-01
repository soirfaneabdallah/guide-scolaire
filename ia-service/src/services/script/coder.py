# ============================================================
# FICHIER: ia-service/src/services/script/coder.py
# DESCRIPTION: Génération de code Manim (version pédagogique)
# ============================================================

import ast
import logging
import re
import shutil

from src.services.llm.ollama_client import OllamaClient
from src.prompts.coder_prompts import build_coder_prompt

logger = logging.getLogger(__name__)


class CoderService:
    """Génère et valide le code Manim pour chaque scène."""

    def __init__(self):
        self.llm = OllamaClient()

    async def code(
        self,
        concept: str,
        narration: str,
        phase: str = "explication",
        level: str = "4ème",
        duration: int = 60,
    ) -> str:
        """Génère du code Manim et refuse les sorties Python invalides."""
        logger.info("💻 [Coder] Scène : %s... (%ss)", concept[:60], duration)

        # MathTex/Tex nécessitent une distribution LaTeX installée.
        allow_latex = all(shutil.which(tool) for tool in ("latex", "dvisvgm"))
        system, user = build_coder_prompt(
            concept=concept,
            narration=narration,
            phase=phase,
            level=level,
            duration=duration,
            allow_latex=allow_latex,
        )

        response = await self.llm.generate(
            prompt=f"{system}\n\n{user}",
            temperature=0.3,
            max_new_tokens=1096,
        )

        code = self._extract_code(response)
        if not self._is_valid_scene_code(code):
            logger.warning(
                "⚠️ [Coder] Code Manim absent ou Python invalide ; "
                "utilisation du rendu de secours sans dépendance LaTeX."
            )
            code = self._fallback_code(concept)

        logger.info("✅ [Coder] Code validé : %s caractères", len(code))
        return code

    def _extract_code(self, text: str) -> str:
        """Extrait le code Python des blocs Markdown ou d'une réponse brute."""
        if not text:
            return ""

        match = re.search(r"```python\s*(.*?)\s*```", text, re.DOTALL | re.IGNORECASE)
        if match:
            return match.group(1).strip()

        match = re.search(r"```\s*(.*?)\s*```", text, re.DOTALL)
        if match:
            return match.group(1).strip()

        if "from manim import" in text and "class " in text:
            return text.strip()

        return ""

    @staticmethod
    def _is_valid_scene_code(code: str) -> bool:
        """Vérifie la syntaxe Python et la présence d'une classe de scène."""
        if not code or "from manim import" not in code:
            return False

        try:
            tree = ast.parse(code)
        except SyntaxError:
            return False

        return any(isinstance(node, ast.ClassDef) for node in tree.body)

    @staticmethod
    def _fallback_code(concept: str) -> str:
        """Scène de secours autonome, sans interpolation Python ni LaTeX."""
        safe_title = repr((concept or "Notion du cours")[:40])
        return f'''from manim import *


class MainScene(Scene):
    def construct(self):
        title = Text({safe_title}, color=BLUE, font_size=38)
        title.scale_to_fit_width(config.frame_width - 1)
        self.play(Write(title))
        self.wait(2)

        definition = Text(
            "Retenons les idées essentielles.",
            color=WHITE,
            font_size=30,
        )
        definition.scale_to_fit_width(config.frame_width - 1)
        definition.next_to(title, DOWN, buff=0.7)
        self.play(FadeIn(definition))
        self.wait(3)

        example = Text(
            "Observer, comprendre, appliquer.",
            color=YELLOW,
            font_size=28,
        )
        example.scale_to_fit_width(config.frame_width - 1)
        self.play(Transform(definition, example))
        self.wait(3)

        self.play(FadeOut(title), FadeOut(definition))
        self.wait(1)
'''
