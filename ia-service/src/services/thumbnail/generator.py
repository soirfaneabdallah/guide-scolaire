# ============================================================
# FICHIER: ia-service/src/services/thumbnail/generator.py
# DESCRIPTION: Génération de miniatures via Manim
# ============================================================

import logging
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

from src.services.llm.ollama_client import OllamaClient

logger = logging.getLogger(__name__)


class ThumbnailGenerator:
    """
    Génère une miniature (image PNG) pour une vidéo pédagogique.

    La miniature contient OBLIGATOIREMENT :
    - Le titre de la vidéo (reformulé)
    - Le logo de la plateforme
    - Un visuel thématique (généré par Manim selon le sujet)
    """

    def __init__(self):
        self.llm = OllamaClient()

    # ============================================================
    # GÉNÉRATION PRINCIPALE
    # ============================================================

    async def generate_thumbnail(
        self,
        title: str,
        subject: str,
        concept: str,
        output_path: str,
    ) -> bool:
        """Génère une miniature pour la vidéo."""
        logger.info(f"🖼️ [Thumbnail] Génération pour '{title}'")

        # 1. Essayer avec le LLM
        manim_code = await self._generate_manim_code(
            title=title,
            subject=subject,
            concept=concept,
        )

        # 2. Valider AVANT de rendre
        if not self._is_valid_manim_code(manim_code):
            logger.warning("⚠️ [Thumbnail] Code LLM invalide → fallback")
            manim_code = self._fallback_template(title, subject)

        # 3. Rendre
        success = self._render_to_png(
            code=manim_code,
            output_path=output_path,
        )

        # 4. Si échec du rendu, retenter avec le fallback
        if not success:
            logger.warning("⚠️ [Thumbnail] Rendu LLM échoué → fallback")
            manim_code = self._fallback_template(title, subject)
            success = self._render_to_png(
                code=manim_code,
                output_path=output_path,
            )

        if success:
            size_ko = Path(output_path).stat().st_size / 1024
            logger.info(f"✅ [Thumbnail] Miniature créée ({size_ko:.1f} Ko)")
        else:
            logger.error("❌ [Thumbnail] Impossible de générer la miniature")

        return success

    # ============================================================
    # VALIDATION DU CODE
    # ============================================================

    @staticmethod
    def _is_valid_manim_code(code: Optional[str]) -> bool:
        """Vérifie que le code Manim est exploitable."""
        if not code or not code.strip():
            return False
        if not code.lstrip().startswith("from manim import"):
            return False
        if "class Thumbnail" not in code:
            return False
        if "```" in code:
            # Balises Markdown résiduelles → code invalide
            return False
        if "def construct(self)" not in code:
            return False
        return True

    # ============================================================
    # GÉNÉRATION DU CODE MANIM (LLM)
    # ============================================================

    async def _generate_manim_code(
        self,
        title: str,
        subject: str,
        concept: str,
    ) -> Optional[str]:
        """Demande au LLM de générer le code Manim pour la miniature."""

        system = """Tu es un expert Manim Community Edition.

⚠️ RÈGLES ABSOLUES ⚠️
1. Réponds UNIQUEMENT avec du code Python, rien d'autre.
2. N'ÉCRIS JAMAIS de balises Markdown (pas de ```, pas de ```python).
3. Commence DIRECTEMENT par : from manim import *
4. Une seule classe : class Thumbnail(Scene)
5. Utilise UNIQUEMENT ces classes Manim :
   Text, MathTex, Paragraph,
   Circle, Square, Triangle, Polygon, Rectangle, RoundedRectangle,
   Line, Arrow, Dot, VGroup, Axes, NumberPlane
   ⚠️ N'INVENTE AUCUNE CLASSE
   (pas de FigureGéométrique, Shape, Icon, Symbol...)
6. Fond sombre : self.camera.background_color = "#0F172A"
7. Titre GRAND (font_size=56) et centré en haut
8. Logo "E-learningAI" en haut à droite
9. Visuel thématique (formes Manim VALIDES)
10. Pas d'animation (self.play) — juste self.add()
11. Termine par self.wait(0.1)

STRUCTURE MINIMALE :

from manim import *

class Thumbnail(Scene):
    def construct(self):
        self.camera.background_color = "#0F172A"

        top_bar = Rectangle(
            width=16, height=1.5,
            fill_color="#4F46E5", fill_opacity=1,
        )
        top_bar.to_edge(UP, buff=0)
        self.add(top_bar)

        title = Text("TITRE", font_size=56, color=WHITE, weight=BOLD)
        title.move_to(UP * 2)
        self.add(title)

        logo = Text("E-learningAI", font_size=24, color="#818CF8", weight=BOLD)
        logo.to_corner(UR, buff=0.4)
        self.add(logo)

        circle = Circle(radius=1.5, color="#50C878", fill_opacity=0.4)
        circle.move_to(DOWN * 1.5)
        self.add(circle)

        self.wait(0.1)

Renvoie le code complet maintenant.
SANS BALISES MARKDOWN. Commence par "from manim import *"."""

        # Remplacer les variables (sans f-string : le template contient des {})
        system = system.replace("{title}", title)
        system = system.replace("{subject}", subject)
        system = system.replace("{concept}", concept)

        user = (
            f"Génère le code Manim complet pour la miniature :\n"
            f"- Titre : {title}\n"
            f"- Matière : {subject}\n"
            f"- Concept : {concept}\n\n"
            f"Réponds UNIQUEMENT avec le code Python, sans balises Markdown."
        )

        try:
            response = await self.llm.complete(
                system=system,
                user=user,
                max_tokens=1500,
            )

            if not response:
                return None

            return self._extract_python_code(response)

        except Exception as e:
            logger.error(
                f"❌ [Thumbnail] Erreur LLM : {type(e).__name__}: {e}"
            )
            return None

    # ============================================================
    # EXTRACTION DU CODE PYTHON
    # ============================================================

    @staticmethod
    def _extract_python_code(text: str) -> Optional[str]:
        """
        Extrait le code Python depuis une réponse LLM.

        Gère 3 cas :
        1. Bloc Markdown ```python ... ```
        2. Texte commençant directement par "from manim"
        3. Texte contenant "from manim" jusqu'à "self.wait(...)"
        """
        if not text:
            return None

        # 1. Bloc Markdown ```python ... ``` ou ``` ... ```
        match = re.search(
            r"```(?:python|py)?\s*\n(.*?)```",
            text,
            re.DOTALL,
        )
        if match:
            code = match.group(1).strip()
            # Nettoyer les éventuels ``` résiduels
            code = code.replace("```", "").strip()
            return code

        # 2. Texte commençant directement par "from manim"
        stripped = text.strip()
        if stripped.startswith("from manim"):
            # Retirer les ``` éventuels en fin
            stripped = stripped.replace("```", "").strip()
            return stripped

        # 3. Isoler de "from manim" jusqu'au dernier "self.wait(...)"
        match = re.search(
            r"(from manim import.*?self\.wait\([^)]*\))",
            text,
            re.DOTALL,
        )
        if match:
            code = match.group(1).strip()
            code = code.replace("```", "").strip()
            return code

        logger.warning("⚠️ [Thumbnail] Impossible d'extraire le code")
        return None

    # ============================================================
    # FALLBACK TEMPLATE
    # ============================================================

    @staticmethod
    def _fallback_template(title: str, subject: str) -> str:
        """
        Template de fallback : miniature simple mais GARANTIE valide.
        Utilisé si le LLM échoue ou génère du code cassé.
        """
        # Échapper les caractères spéciaux
        safe_title = title.replace('"', '\\"').replace("'", "\\'")
        safe_subject = subject.replace('"', '\\"').replace("'", "\\'")

        # Tronquer si trop long
        if len(safe_title) > 60:
            safe_title = safe_title[:57] + "..."

        return f'''from manim import *

class Thumbnail(Scene):
    def construct(self):
        self.camera.background_color = "#0F172A"

        # Bande colorée en haut
        top_bar = Rectangle(
            width=16, height=1.8,
            fill_color="#4F46E5", fill_opacity=1,
        )
        top_bar.to_edge(UP, buff=0)
        self.add(top_bar)

        # Titre
        title = Text("{safe_title}", font_size=56, color=WHITE, weight=BOLD)
        title.move_to(UP * 2)
        if title.width > 14:
            title.scale_to_fit_width(14)
        self.add(title)

        # Sous-titre (matière)
        subtitle = Text("{safe_subject}", font_size=28, color="#818CF8")
        subtitle.next_to(title, DOWN, buff=0.4)
        self.add(subtitle)

        # Logo
        logo = Text("E-learningAI", font_size=24, color="#818CF8", weight=BOLD)
        logo.to_corner(UR, buff=0.4)
        self.add(logo)

        # Visuel : formes géométriques décoratives
        circle = Circle(radius=1.2, color="#4F46E5", fill_opacity=0.3)
        circle.move_to(DOWN * 1.5 + LEFT * 2.5)

        square = Square(side_length=1.4, color="#F5A623", fill_opacity=0.3)
        square.move_to(DOWN * 1.5)

        triangle = Triangle(color="#50C878", fill_opacity=0.3)
        triangle.scale(1.4)
        triangle.move_to(DOWN * 1.5 + RIGHT * 2.5)

        shapes = VGroup(circle, square, triangle)
        self.add(shapes)

        self.wait(0.1)
'''

    # ============================================================
    # RENDU MANIM → PNG
    # ============================================================

    @staticmethod
    def _render_to_png(code: str, output_path: str) -> bool:
        """Rend le code Manim en image PNG."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)

            # Écrire le code
            code_file = tmp_path / "thumbnail.py"
            code_file.write_text(code, encoding="utf-8")

            cmd = [
                sys.executable, "-m", "manim",
                "-ql",
                "-s",
                "--format=png",
                "--disable_caching",
                "--media_dir", str(tmp_path / "media"),
                str(code_file),
                "Thumbnail",
            ]

            try:
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=120,
                )

                if result.returncode != 0:
                    logger.error(
                        f"❌ [Thumbnail] Manim échoué:\n"
                        f"{result.stderr[-1500:]}"
                    )
                    return False

                # Trouver le PNG produit
                png_files = list((tmp_path / "media").rglob("Thumbnail*.png"))
                if not png_files:
                    png_files = list((tmp_path / "media").rglob("*.png"))

                if not png_files:
                    logger.error("❌ [Thumbnail] Aucun PNG produit")
                    return False

                shutil.copy(png_files[0], output_path)
                return True

            except subprocess.TimeoutExpired:
                logger.error("❌ [Thumbnail] Timeout Manim")
                return False
            except Exception as e:
                logger.error(
                    f"❌ [Thumbnail] Erreur : {type(e).__name__}: {e}"
                )
                return False