"""Small, deterministic grading rules for objective exercise answers.

Open-ended answers are never scored by string heuristics. They remain pending
for teacher review rather than receiving a fabricated mark.
"""

import re
import unicodedata
from decimal import Decimal, InvalidOperation
from typing import Any


def normalize_text(value: str) -> str:
    """Normalize whitespace, case and accents for simple short-answer checks."""
    decomposed = unicodedata.normalize("NFKD", value.strip().casefold())
    without_marks = "".join(
        character for character in decomposed
        if not unicodedata.combining(character)
    )
    return re.sub(r"\s+", " ", without_marks)


def grade_answer(
    answer_type: str,
    submitted_answer: str,
    correct_answer: str | None,
    accepted_answers: list[str] | None = None,
    numeric_tolerance: float = 0.01,
) -> dict[str, Any]:
    """Return a conservative, explainable result without revealing the answer."""
    answer = submitted_answer.strip()
    if not answer:
        raise ValueError("La réponse ne peut pas être vide.")

    if answer_type == "open_text":
        return {
            "is_correct": None,
            "score_percent": None,
            "status": "review_required",
            "feedback": (
                "Votre réponse a bien été enregistrée. "
                "Elle nécessite une correction par un enseignant."
            ),
        }

    if answer_type == "single_choice":
        if not correct_answer:
            raise ValueError("La correction de cet exercice n'est pas configurée.")
        is_correct = normalize_text(answer) == normalize_text(correct_answer)
    elif answer_type == "short_text":
        expected = [correct_answer, *(accepted_answers or [])]
        normalized_expected = {normalize_text(item) for item in expected if item}
        if not normalized_expected:
            raise ValueError("La correction de cet exercice n'est pas configurée.")
        is_correct = normalize_text(answer) in normalized_expected
    elif answer_type == "numeric":
        try:
            submitted = Decimal(answer.replace(",", "."))
            expected = Decimal(correct_answer.replace(",", "."))
            tolerance = Decimal(str(max(0.0, numeric_tolerance)))
        except (InvalidOperation, ValueError):
            is_correct = False
        else:
            is_correct = (
                submitted.is_finite()
                and expected.is_finite()
                and abs(submitted - expected) <= tolerance
            )
    else:
        raise ValueError("Type de réponse non pris en charge.")

    return {
        "is_correct": is_correct,
        "score_percent": 100.0 if is_correct else 0.0,
        "status": "correct" if is_correct else "incorrect",
        "feedback": (
            "Bonne réponse. Vous avez compris la notion."
            if is_correct
            else "Ce n'est pas encore la bonne réponse. Relisez les indices et réessayez."
        ),
    }
