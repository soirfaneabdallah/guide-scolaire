# ia-service/src/api/routes/exercises.py

import logging
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ...services.exercise.orchestrator import ExerciseOrchestrator

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/exercises", tags=["exercises"])

# Instance unique
orchestrator = ExerciseOrchestrator()


class GenerateExercisesRequest(BaseModel):
    topic: str
    subject: str
    level: str
    num_exercises: int = Field(default=5, ge=1, le=20)
    difficulty: str = "moyen"
    include_corrections: bool = True
    max_attempts: int = Field(default=3, ge=1, le=5)


@router.post("/generate-pdf")
async def generate_pdf(request: GenerateExercisesRequest):
    """
    Génère des exercices en PDF avec le système agentique.

    Flux : Planner → Generator → Validator → Compiler
           (avec boucle de correction automatique)
    """
    try:
        state = await orchestrator.generate(
            topic=request.topic,
            subject=request.subject,
            level=request.level,
            num_exercises=request.num_exercises,
            difficulty=request.difficulty,
            include_corrections=request.include_corrections,
            max_attempts=request.max_attempts,
        )

        # Vérifier le résultat
        if not state.compilation or not state.compilation.success:
            raise HTTPException(
                500,
                f"Échec de la génération après {state.attempt} tentative(s). "
                f"Erreurs : {state.compilation.errors if state.compilation else 'inconnues'}"
            )

        # Retourner le PDF
        filename = f"exercices_{request.subject}_{request.level}.pdf"
        return Response(
            content=state.compilation.pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "X-Attempts": str(state.attempt),
                "X-Score": f"{state.validation.score:.2f}" if state.validation else "0",
            },
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Erreur génération PDF")
        raise HTTPException(500, f"Erreur : {str(e)}")


@router.post("/generate-latex")
async def generate_latex(request: GenerateExercisesRequest):
    """Génère uniquement le LaTeX (pas de compilation)."""
    try:
        state = await orchestrator.generate(
            topic=request.topic,
            subject=request.subject,
            level=request.level,
            num_exercises=request.num_exercises,
            difficulty=request.difficulty,
            include_corrections=request.include_corrections,
            max_attempts=request.max_attempts,
        )

        return {
            "latex_content": state.latex_content,
            "full_latex": state.full_latex,
            "plan": state.plan.dict() if state.plan else None,
            "validation": state.validation.dict() if state.validation else None,
            "attempts": state.attempt,
            "history": state.history,
        }

    except Exception as e:
        logger.exception("Erreur génération LaTeX")
        raise HTTPException(500, f"Erreur : {str(e)}")


@router.get("/health")
async def health():
    """Vérifie que l'orchestrateur est prêt."""
    return {
        "status": "ok",
        "agents": [
            "PlannerAgent",
            "GeneratorAgent",
            "ValidatorAgent",
            "CompilerAgent",
        ],
    }