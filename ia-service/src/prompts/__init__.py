# ============================================================
# FICHIER: ia-service/src/prompts/__init__.py
# DESCRIPTION: Exports des prompts pédagogiques
# ============================================================

# Le prompt de chat est une dépendance centrale : un import manquant doit
# faire échouer le démarrage du service plutôt que produire des réponses vides.
from src.llm.prompt import build_prompt, build_video_prompt

from .coder_prompts import build_coder_prompt
from .narrator_prompts import build_narrator_prompt
from .planner_prompts import build_planner_prompt

__all__ = [
    "build_prompt",
    "build_video_prompt",
    "build_planner_prompt",
    "build_narrator_prompt",
    "build_coder_prompt",
]
