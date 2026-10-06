# ia-service/src/services/exercise/agents/compiler_agent.py

import logging
import re
from ..agents.base_agent import BaseAgent
from ..schemas import AgentState, CompilationResult
from ..compiler import LatexCompiler
from ..generator import ExerciseGenerator

logger = logging.getLogger(__name__)


class CompilerAgent(BaseAgent):
    name = "CompilerAgent"

    def __init__(self, compiler: LatexCompiler, generator: ExerciseGenerator):
        super().__init__()
        self.compiler = compiler
        self.generator = generator

    async def run(self, state: AgentState) -> AgentState:
        if not state.latex_content:
            raise ValueError("Aucun LaTeX à compiler")

        self.log("Compilation du LaTeX en PDF")

        # 1. Envelopper dans le template
        title = f"Exercices — {state.topic}"
        full_latex = self.generator.wrap_in_template(
            state.latex_content,
            title=title,
            subject=state.subject,
            level=state.level,
        )
        state.full_latex = full_latex

        # 2. Compiler
        try:
            pdf_bytes = self.compiler.compile(full_latex)
            state.compilation = CompilationResult(
                success=True,
                pdf_bytes=pdf_bytes,
            )
            state.add_history(
                self.name,
                "compile",
                f"PDF généré ({len(pdf_bytes)} octets)",
            )
            self.log(f"PDF compilé ({len(pdf_bytes)} octets)")

        except Exception as e:
            error_msg = str(e)
            errors = self._extract_errors(error_msg)
            state.compilation = CompilationResult(
                success=False,
                errors=errors,
                log=error_msg,
            )
            state.add_history(
                self.name,
                "compile_failed",
                f"{len(errors)} erreurs",
            )
            self.log(f"Compilation échouée : {len(errors)} erreurs", "error")

        return state

    def _extract_errors(self, log: str) -> list[str]:
        """Extrait les erreurs LaTeX du log."""
        errors = []
        lines = log.split("\n")
        for i, line in enumerate(lines):
            if line.strip().startswith("!"):
                # Prendre la ligne d'erreur + contexte
                error = line.strip()
                if i + 1 < len(lines):
                    error += " → " + lines[i + 1].strip()
                errors.append(error)
        return errors[:10]