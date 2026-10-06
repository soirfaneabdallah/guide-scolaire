# ia-service/src/services/exercise/agents/planner_agent.py

import json
import logging
from ..agents.base_agent import BaseAgent
from ..schemas import AgentState, ExercisePlan, ExercisePlanItem, Difficulty, ExerciseType
from ...llm.ollama_client import OllamaClient

logger = logging.getLogger(__name__)

PLANNER_SYSTEM_PROMPT = """Tu es un professeur expert qui planifie des exercices pédagogiques.

Ton rôle : analyser un sujet et produire un PLAN structuré en JSON.

RÈGLES :
1. Réponds UNIQUEMENT en JSON valide, rien d'autre.
2. Pas de ```json ni de ``` autour.
3. Le JSON doit respecter EXACTEMENT ce schéma :

{
  "objectives": ["objectif 1", "objectif 2"],
  "concepts": ["concept 1", "concept 2"],
  "exercises": [
    {
      "number": 1,
      "title": "Titre de l'exercice",
      "type": "calcul|demonstration|application|probleme|qcm|graphique",
      "difficulty": "facile|moyen|difficile",
      "concepts": ["concept utilisé"],
      "estimated_duration_min": 10,
      "hints": ["indice 1", "indice 2"]
    }
  ]
}

4. La difficulté doit être progressive : commence facile, termine difficile.
5. Les concepts doivent être adaptés au niveau demandé.
6. Chaque exercice doit avoir un titre court et descriptif.
"""


class PlannerAgent(BaseAgent):
    name = "PlannerAgent"

    def __init__(self, ollama: OllamaClient):
        super().__init__()
        self.ollama = ollama

    async def run(self, state: AgentState) -> AgentState:
        self.log(f"Planification de {state.num_exercises} exercices sur '{state.topic}'")

        user_prompt = f"""Planifie {state.num_exercises} exercices.

**Sujet** : {state.topic}
**Matière** : {state.subject}
**Niveau** : {state.level}
**Difficulté cible** : {state.difficulty.value}
**Corrections** : {"oui" if state.include_corrections else "non"}

Produis le JSON du plan."""

        raw = await self.ollama.generate(
            prompt=user_prompt,
            system=PLANNER_SYSTEM_PROMPT,
            temperature=0.3,
            max_tokens=2000,
        )

        plan = self._parse_plan(raw, state)
        state.plan = plan
        state.add_history(
            self.name,
            "plan",
            f"{len(plan.exercises)} exercices planifiés",
        )

        self.log(f"Plan créé : {len(plan.exercises)} exercices")
        return state

    def _parse_plan(self, raw: str, state: AgentState) -> ExercisePlan:
        """Parse le JSON du LLM et le convertit en ExercisePlan."""
        # Nettoyer
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        raw = raw.strip()

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            self.log(f"JSON invalide, fallback: {e}", "warning")
            return self._fallback_plan(state)

        try:
            exercises = []
            for i, ex in enumerate(data.get("exercises", [])[:state.num_exercises], 1):
                exercises.append(ExercisePlanItem(
                    number=ex.get("number", i),
                    title=ex.get("title", f"Exercice {i}"),
                    type=self._safe_enum(ex.get("type"), ExerciseType, ExerciseType.APPLICATION),
                    difficulty=self._safe_enum(ex.get("difficulty"), Difficulty, state.difficulty),
                    concepts=ex.get("concepts", []),
                    estimated_duration_min=ex.get("estimated_duration_min", 10),
                    hints=ex.get("hints", []),
                ))

            if not exercises:
                return self._fallback_plan(state)

            return ExercisePlan(
                topic=state.topic,
                subject=state.subject,
                level=state.level,
                objectives=data.get("objectives", []),
                concepts=data.get("concepts", []),
                exercises=exercises,
                include_corrections=state.include_corrections,
            )
        except Exception as e:
            self.log(f"Erreur parsing plan: {e}", "error")
            return self._fallback_plan(state)

    def _safe_enum(self, value, enum_class, default):
        """Convertit une valeur en enum, avec fallback."""
        if value is None:
            return default
        try:
            return enum_class(value.lower())
        except (ValueError, AttributeError):
            return default

    def _fallback_plan(self, state: AgentState) -> ExercisePlan:
        """Plan de secours si le LLM échoue."""
        self.log("Utilisation du plan de secours", "warning")
        exercises = []
        difficulties = [Difficulty.FACILE, Difficulty.MOYEN, Difficulty.DIFFICILE]
        for i in range(1, state.num_exercises + 1):
            exercises.append(ExercisePlanItem(
                number=i,
                title=f"Exercice {i} — {state.topic}",
                type=ExerciseType.APPLICATION,
                difficulty=difficulties[min(i - 1, len(difficulties) - 1)],
                concepts=[state.topic],
                estimated_duration_min=10,
                hints=[],
            ))
        return ExercisePlan(
            topic=state.topic,
            subject=state.subject,
            level=state.level,
            objectives=[f"Maîtriser {state.topic}"],
            concepts=[state.topic],
            exercises=exercises,
            include_corrections=state.include_corrections,
        )