# ia-service/src/services/exercise/schemas.py

from pydantic import BaseModel, Field
from typing import Optional, Literal
from enum import Enum


class Difficulty(str, Enum):
    FACILE = "facile"
    MOYEN = "moyen"
    DIFFICILE = "difficile"


class ExerciseType(str, Enum):
    CALCUL = "calcul"
    DEMONSTRATION = "demonstration"
    APPLICATION = "application"
    PROBLEME = "probleme"
    QCM = "qcm"
    GRAPHIQUE = "graphique"


class ExercisePlanItem(BaseModel):
    """Un exercice planifié par le Planner Agent."""
    number: int
    title: str
    type: ExerciseType
    difficulty: Difficulty
    concepts: list[str] = Field(default_factory=list)
    estimated_duration_min: int = 10
    hints: list[str] = Field(default_factory=list)


class ExercisePlan(BaseModel):
    """Plan complet généré par le Planner Agent."""
    topic: str
    subject: str
    level: str
    objectives: list[str] = Field(default_factory=list)
    concepts: list[str] = Field(default_factory=list)
    exercises: list[ExercisePlanItem] = Field(default_factory=list)
    include_corrections: bool = True


class ValidationIssue(BaseModel):
    """Un problème détecté par le Validator Agent."""
    severity: Literal["error", "warning", "info"]
    category: Literal[
        "syntax", "pedagogy", "difficulty", "coherence",
        "latex", "math", "completeness"
    ]
    message: str
    location: Optional[str] = None  # ex: "exercice 2"
    suggestion: Optional[str] = None


class ValidationResult(BaseModel):
    """Résultat du Validator Agent."""
    is_valid: bool
    issues: list[ValidationIssue] = Field(default_factory=list)
    score: float = Field(default=0.0, ge=0.0, le=1.0)
    summary: str = ""


class CompilationResult(BaseModel):
    """Résultat du Compiler Agent."""
    success: bool
    pdf_bytes: Optional[bytes] = None
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    log: str = ""


class AgentState(BaseModel):
    """État partagé entre les agents (mémoire de travail)."""
    # Input
    topic: str
    subject: str
    level: str
    num_exercises: int = 5
    difficulty: Difficulty = Difficulty.MOYEN
    include_corrections: bool = True

    # Plan
    plan: Optional[ExercisePlan] = None

    # Génération
    latex_content: Optional[str] = None  # contenu seul
    full_latex: Optional[str] = None     # avec template

    # Validation
    validation: Optional[ValidationResult] = None

    # Compilation
    compilation: Optional[CompilationResult] = None

    # Boucle
    attempt: int = 0
    max_attempts: int = 3

    # Historique
    history: list[dict] = Field(default_factory=list)

    def add_history(self, agent: str, action: str, result: str):
        self.history.append({
            "attempt": self.attempt,
            "agent": agent,
            "action": action,
            "result": result,
        })