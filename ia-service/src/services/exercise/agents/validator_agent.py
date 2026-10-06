# ia-service/src/services/exercise/agents/validator_agent.py

import re
import logging
from ..agents.base_agent import BaseAgent
from ..schemas import AgentState, ValidationResult, ValidationIssue
from ...llm.ollama_client import OllamaClient

logger = logging.getLogger(__name__)

VALIDATOR_SYSTEM_PROMPT = """Tu es un expert en LaTeX et en pédagogie.

Ton rôle : analyser du code LaTeX d'exercices et détecter les problèmes.

Réponds UNIQUEMENT en JSON :

{
  "is_valid": true/false,
  "score": 0.0 à 1.0,
  "summary": "résumé court",
  "issues": [
    {
      "severity": "error|warning|info",
      "category": "syntax|pedagogy|difficulty|coherence|latex|math|completeness",
      "message": "description du problème",
      "location": "exercice 2",
      "suggestion": "comment corriger"
    }
  ]
}

Critères :
- syntax : LaTeX valide ? accolades équilibrées ? environnements fermés ?
- pedagogy : les exercices sont-ils adaptés au niveau ?
- difficulty : la difficulté est-elle progressive ?
- coherence : les exercices sont-ils cohérents avec le sujet ?
- completeness : tous les exercices demandés sont-ils présents ?
- math : les formules mathématiques sont-elles correctes ?
"""


class ValidatorAgent(BaseAgent):
    name = "ValidatorAgent"

    # Commandes LaTeX dangereuses
    DANGEROUS = [
        r"\\write18", r"\\input\{/", r"\\include\{/",
        r"\\openout", r"\\read", r"\\catcode",
    ]

    def __init__(self, ollama: OllamaClient):
        super().__init__()
        self.ollama = ollama

    async def run(self, state: AgentState) -> AgentState:
        if not state.latex_content:
            raise ValueError("Aucun LaTeX à valider")

        self.log("Validation du LaTeX")

        issues: list[ValidationIssue] = []

        # 1. Validation syntaxique (règles)
        issues.extend(self._validate_syntax(state.latex_content))

        # 2. Validation LLM (pédagogique)
        llm_issues, llm_score = await self._validate_with_llm(state)
        issues.extend(llm_issues)

        # 3. Score global
        errors = [i for i in issues if i.severity == "error"]
        warnings = [i for i in issues if i.severity == "warning"]

        score = max(0.0, 1.0 - 0.3 * len(errors) - 0.1 * len(warnings))
        score = (score + llm_score) / 2

        is_valid = len(errors) == 0 and score >= 0.6

        state.validation = ValidationResult(
            is_valid=is_valid,
            issues=issues,
            score=score,
            summary=f"{len(errors)} erreurs, {len(warnings)} avertissements",
        )

        state.add_history(
            self.name,
            "validate",
            f"score={score:.2f}, valid={is_valid}, {len(issues)} issues",
        )

        self.log(f"Validation : score={score:.2f}, valid={is_valid}")
        return state

    def _validate_syntax(self, latex: str) -> list[ValidationIssue]:
        """Validation syntaxique par règles."""
        issues = []

        # Commandes dangereuses
        for cmd in self.DANGEROUS:
            if re.search(cmd, latex):
                issues.append(ValidationIssue(
                    severity="error",
                    category="syntax",
                    message=f"Commande dangereuse détectée : {cmd}",
                    suggestion="Retirer cette commande",
                ))

        # Accolades équilibrées
        if latex.count("{") != latex.count("}"):
            issues.append(ValidationIssue(
                severity="error",
                category="syntax",
                message=f"Accolades non équilibrées : "
                        f"{latex.count('{')} '{{' vs {latex.count('}')} '}}'",
                suggestion="Vérifier les accolades",
            ))

        # Environnements équilibrés
        begins = re.findall(r"\\begin\{(\w+\*?)\}", latex)
        ends = re.findall(r"\\end\{(\w+\*?)\}", latex)

        if len(begins) != len(ends):
            issues.append(ValidationIssue(
                severity="error",
                category="syntax",
                message=f"Environnements non équilibrés : "
                        f"{len(begins)} begin vs {len(ends)} end",
                suggestion="Vérifier les \\begin et \\end",
            ))
        else:
            # Vérifier l'ordre LIFO
            stack = []
            for match in re.finditer(r"\\(begin|end)\{(\w+\*?)\}", latex):
                action, env = match.group(1), match.group(2)
                if action == "begin":
                    stack.append(env)
                else:
                    if not stack or stack.pop() != env:
                        issues.append(ValidationIssue(
                            severity="error",
                            category="syntax",
                            message=f"Environnement mal fermé : {env}",
                            suggestion="Vérifier l'ordre des environnements",
                        ))
                        break

        # Au moins un exercice
        if "\\begin{exercice}" not in latex:
            issues.append(ValidationIssue(
                severity="error",
                category="completeness",
                message="Aucun environnement 'exercice' trouvé",
                suggestion="Ajouter au moins un \\begin{exercice}",
            ))

        # Nombre d'exercices
        num_ex = latex.count("\\begin{exercice}")
        if num_ex == 0:
            issues.append(ValidationIssue(
                severity="error",
                category="completeness",
                message="Aucun exercice généré",
            ))

        return issues

    async def _validate_with_llm(
        self, state: AgentState
    ) -> tuple[list[ValidationIssue], float]:
        """Validation pédagogique par LLM."""
        # Tronquer si trop long
        latex = state.latex_content
        if len(latex) > 6000:
            latex = latex[:6000] + "\n... [tronqué]"

        prompt = f"""Analyse ces exercices LaTeX.

**Sujet** : {state.topic}
**Matière** : {state.subject}
**Niveau** : {state.level}
**Difficulté cible** : {state.difficulty.value}
**Nombre d'exercices attendus** : {state.num_exercises}

**Code LaTeX** :
{latex}

Produis ton analyse en JSON."""

        try:
            raw = await self.ollama.generate(
                prompt=prompt,
                system=VALIDATOR_SYSTEM_PROMPT,
                temperature=0.2,
                max_tokens=1500,
            )

            import json
            raw = raw.strip()
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            raw = raw.strip()

            data = json.loads(raw)

            issues = [
                ValidationIssue(
                    severity=i.get("severity", "info"),
                    category=i.get("category", "pedagogy"),
                    message=i.get("message", ""),
                    location=i.get("location"),
                    suggestion=i.get("suggestion"),
                )
                for i in data.get("issues", [])
            ]
            score = float(data.get("score", 0.7))

            return issues, score

        except Exception as e:
            self.log(f"Validation LLM échouée : {e}", "warning")
            return [], 0.7