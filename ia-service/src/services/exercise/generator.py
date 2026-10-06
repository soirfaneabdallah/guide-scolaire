# ia-service/src/services/exercise/generator.py

import re
import logging
from datetime import datetime
from pathlib import Path

from ..llm.ollama_client import OllamaClient

logger = logging.getLogger(__name__)

TEMPLATE_PATH = Path(__file__).parent.parent.parent / "templates" / "exercise_template.tex"


class ExerciseGenerator:
    def __init__(self, ollama_client: OllamaClient):
        self.ollama = ollama_client

    async def generate(self, topic: str, subject: str, level: str,
                    num_exercises: int = 5, difficulty: str = "moyen",
                    include_corrections: bool = True) -> str:
        # ... (génération LaTeX simple, gardée pour fallback)
        ...

    def wrap_in_template(self, latex_content: str, title: str,
                        subject: str, level: str) -> str:
        """Enveloppe le contenu dans le template complet."""
        if not TEMPLATE_PATH.exists():
            raise FileNotFoundError(
                f"Template introuvable : {TEMPLATE_PATH}"
            )

        template = TEMPLATE_PATH.read_text(encoding="utf-8")
        date_str = datetime.now().strftime("%d/%m/%Y")

        template = template.replace("%%TITLE%%", title)
        template = template.replace("%%SUBJECT%%", subject)
        template = template.replace("%%LEVEL%%", level)
        template = template.replace("%%DATE%%", date_str)
        template = template.replace("%%CONTENT%%", latex_content)

        return template