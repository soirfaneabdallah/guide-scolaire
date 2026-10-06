# ia-service/src/services/exercise/agents/generator_agent.py

import logging
from ..agents.base_agent import BaseAgent
from ..schemas import AgentState, ValidationResult
from ...llm.ollama_client import OllamaClient

logger = logging.getLogger(__name__)

GENERATOR_SYSTEM_PROMPT = """Tu es un professeur expert qui génère des exercices en LaTeX.

RÈGLES STRICTES :
1. Réponds UNIQUEMENT avec du code LaTeX, rien d'autre.
2. Pas de ```latex ni de ``` autour du code.
3. N'inclus PAS le préambule (documentclass, usepackage, begin{document}).
4. Utilise UNIQUEMENT les environnements `exercice` et `correction`.
5. Format EXACT :

\\begin{exercice}[1]
Énoncé...
\\end{exercice}

\\begin{correction}
Correction détaillée...
\\end{correction}

6. Pour les maths, utilise $...$ (inline) ou \\[...\\] (display).
7. Pour les listes, utilise itemize ou enumerate.
8. Sois précis, rigoureux, pédagogique.
9. Adapte la difficulté au niveau demandé.
"""


class GeneratorAgent(BaseAgent):
    name = "GeneratorAgent"

    def __init__(self, ollama: OllamaClient):
        super().__init__()
        self.ollama = ollama

    async def run(self, state: AgentState) -> AgentState:
        if not state.plan:
            raise ValueError("Le plan doit être défini avant la génération")

        # Déterminer si c'est une régénération (correction d'erreurs)
        is_retry = state.attempt > 0
        if is_retry:
            self.log(f"Régénération (tentative {state.attempt + 1})")
        else:
            self.log("Génération initiale du LaTeX")

        user_prompt = self._build_prompt(state, is_retry)

        raw = await self.ollama.generate(
            prompt=user_prompt,
            system=GENERATOR_SYSTEM_PROMPT,
            temperature=0.7 if not is_retry else 0.4,
            max_tokens=4000,
        )

        latex = self._clean_latex(raw)
        state.latex_content = latex
        state.add_history(
            self.name,
            "generate" if not is_retry else "regenerate",
            f"{len(latex)} caractères",
        )

        self.log(f"LaTeX généré ({len(latex)} caractères)")
        return state

    def _build_prompt(self, state: AgentState, is_retry: bool) -> str:
        plan = state.plan

        # Décrire les exercices
        ex_desc = "\n".join([
            f"{ex.number}. **{ex.title}** "
            f"(type: {ex.type.value}, difficulté: {ex.difficulty.value}) "
            f"— concepts: {', '.join(ex.concepts)}"
            for ex in plan.exercises
        ])

        prompt = f"""Génère les exercices suivants en LaTeX.

**Sujet** : {state.topic}
**Matière** : {state.subject}
**Niveau** : {state.level}

**Objectifs** :
{chr(10).join(f"- {o}" for o in plan.objectives)}

**Concepts** :
{chr(10).join(f"- {c}" for c in plan.concepts)}

**Exercices à générer** :
{ex_desc}

**Corrections** : {"Inclus les corrections" if state.include_corrections else "Pas de corrections"}
"""

        # Si c'est une régénération, ajouter les erreurs précédentes
        if is_retry and state.validation:
            prompt += f"""

⚠️ ATTENTION : La génération précédente a échoué avec les erreurs suivantes.
Corrige-les TOUTES :

{self._format_issues(state.validation)}
"""

        if is_retry and state.compilation and state.compilation.errors:
            prompt += f"""

⚠️ ERREURS DE COMPILATION LaTeX à corriger :

{chr(10).join(state.compilation.errors[:10])}
"""

        prompt += "\n\nGénère maintenant le code LaTeX."
        return prompt

    def _format_issues(self, validation: ValidationResult) -> str:
        lines = []
        for issue in validation.issues:
            if issue.severity == "error":
                lines.append(f"❌ [{issue.category}] {issue.message}")
                if issue.location:
                    lines.append(f"   → {issue.location}")
                if issue.suggestion:
                    lines.append(f"   💡 {issue.suggestion}")
        return "\n".join(lines[:15])

    def _clean_latex(self, content: str) -> str:
        """Nettoie les artefacts du LLM."""
        import re

        # Retirer les ```latex ... ```
        content = re.sub(r"^```(?:latex|tex)?\s*", "", content, flags=re.MULTILINE)
        content = re.sub(r"\s*```$", "", content, flags=re.MULTILINE)

        # Retirer le préambule si présent
        if "\\begin{document}" in content:
            content = content.split("\\begin{document}", 1)[1]
        if "\\end{document}" in content:
            content = content.split("\\end{document}", 1)[0]

        # Retirer documentclass et usepackage
        content = re.sub(r"\\documentclass.*?\n", "", content)
        content = re.sub(r"\\usepackage.*?\n", "", content)

        return content.strip()