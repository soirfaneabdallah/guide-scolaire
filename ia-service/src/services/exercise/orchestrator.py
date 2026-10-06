# ia-service/src/services/exercise/orchestrator.py

import logging
from datetime import datetime

from .agents.planner_agent import PlannerAgent
from .agents.generator_agent import GeneratorAgent
from .agents.validator_agent import ValidatorAgent
from .agents.compiler_agent import CompilerAgent
from .schemas import AgentState, Difficulty
from ..llm.ollama_client import OllamaClient
from .compiler import LatexCompiler
from .generator import ExerciseGenerator

logger = logging.getLogger(__name__)


class ExerciseOrchestrator:
    """
    Orchestrateur agentique pour la génération d'exercices.

    Flux :
        Planner → Generator → Validator → Compiler
                        ↑           │
                        └───────────┘
                     (boucle correction)
                     max 3 tentatives
    """

    def __init__(self):
        ollama = OllamaClient()
        compiler = LatexCompiler()
        generator = ExerciseGenerator(ollama)

        # Agents
        self.planner = PlannerAgent(ollama)
        self.generator = GeneratorAgent(ollama)
        self.validator = ValidatorAgent(ollama)
        self.compiler = CompilerAgent(compiler, generator)

    async def generate(
        self,
        topic: str,
        subject: str,
        level: str,
        num_exercises: int = 5,
        difficulty: str = "moyen",
        include_corrections: bool = True,
        max_attempts: int = 3,
    ) -> AgentState:
        """
        Génère des exercices avec le système agentique.

        Returns:
            AgentState final avec le PDF (si succès) ou les erreurs
        """
        # État initial
        state = AgentState(
            topic=topic,
            subject=subject,
            level=level,
            num_exercises=num_exercises,
            difficulty=Difficulty(difficulty),
            include_corrections=include_corrections,
            max_attempts=max_attempts,
        )

        logger.info(f"🎯 Démarrage orchestration : '{topic}' ({level})")

        # ============================================================
        # ÉTAPE 1 : PLANNER (une seule fois)
        # ============================================================
        try:
            state = await self.planner.run(state)
        except Exception as e:
            logger.exception("Planner a échoué")
            raise RuntimeError(f"Échec du planning : {e}")

        # ============================================================
        # BOUCLE : GENERATOR → VALIDATOR → COMPILER
        # ============================================================
        for attempt in range(1, max_attempts + 1):
            state.attempt = attempt
            logger.info(f"🔄 Tentative {attempt}/{max_attempts}")

            # --------------------------------------------------------
            # GENERATOR
            # --------------------------------------------------------
            try:
                state = await self.generator.run(state)
            except Exception as e:
                logger.exception("Generator a échoué")
                if attempt == max_attempts:
                    raise RuntimeError(f"Échec de la génération : {e}")
                continue

            # --------------------------------------------------------
            # VALIDATOR
            # --------------------------------------------------------
            try:
                state = await self.validator.run(state)
            except Exception as e:
                logger.exception("Validator a échoué")
                if attempt == max_attempts:
                    raise RuntimeError(f"Échec de la validation : {e}")
                continue

            # Si la validation échoue, on régénère (sauf dernière tentative)
            if not state.validation.is_valid:
                if attempt < max_attempts:
                    logger.warning(
                        f"⚠️ Validation échouée (score={state.validation.score:.2f}), "
                        f"régénération..."
                    )
                    continue
                else:
                    logger.error(
                        f"❌ Validation échouée après {max_attempts} tentatives"
                    )
                    # On tente quand même la compilation
                    # (parfois le LLM est trop sévère)

            # --------------------------------------------------------
            # COMPILER
            # --------------------------------------------------------
            try:
                state = await self.compiler.run(state)
            except Exception as e:
                logger.exception("Compiler a échoué")
                if attempt == max_attempts:
                    raise RuntimeError(f"Échec de la compilation : {e}")
                continue

            # Si la compilation réussit, on a fini
            if state.compilation and state.compilation.success:
                logger.info(
                    f"✅ Succès après {attempt} tentative(s) — "
                    f"score={state.validation.score:.2f}"
                )
                return state

            # Sinon, on régénère (sauf dernière tentative)
            if attempt < max_attempts:
                logger.warning(
                    f"⚠️ Compilation échouée, régénération "
                    f"({len(state.compilation.errors)} erreurs)..."
                )
            else:
                logger.error(
                    f"❌ Compilation échouée après {max_attempts} tentatives"
                )

        # Si on arrive ici, tout a échoué
        return state