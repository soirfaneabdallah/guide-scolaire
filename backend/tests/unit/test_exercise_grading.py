import unittest

from app.services.exercise_grading import grade_answer, normalize_text


class ExerciseGradingTests(unittest.TestCase):
    def test_short_answer_ignores_case_accents_and_extra_spaces(self):
        self.assertTrue(
            grade_answer(
                "short_text",
                "  L'ÉNERGIE   solaire ",
                "L'énergie solaire",
            )["is_correct"]
        )

    def test_short_answer_accepts_teacher_defined_variants(self):
        self.assertTrue(
            grade_answer(
                "short_text",
                "H2O",
                "eau",
                accepted_answers=["H₂O", "H2O"],
            )["is_correct"]
        )

    def test_short_answer_can_use_only_teacher_defined_variants(self):
        self.assertTrue(
            grade_answer(
                "short_text",
                "H2O",
                None,
                accepted_answers=["H2O", "eau"],
            )["is_correct"]
        )

    def test_numeric_answer_rejects_nan_and_infinity(self):
        self.assertFalse(grade_answer("numeric", "NaN", "1")["is_correct"])
        self.assertFalse(grade_answer("numeric", "Infinity", "1")["is_correct"])

    def test_numeric_answer_uses_configured_tolerance(self):
        self.assertTrue(
            grade_answer("numeric", "3,141", "3.14", numeric_tolerance=0.002)[
                "is_correct"
            ]
        )

    def test_invalid_numeric_answer_is_incorrect_not_an_exception(self):
        self.assertFalse(grade_answer("numeric", "trois", "3")["is_correct"])

    def test_open_text_is_not_automatically_scored(self):
        result = grade_answer("open_text", "Ma réponse argumentée", None)
        self.assertIsNone(result["is_correct"])
        self.assertEqual(result["status"], "review_required")

    def test_empty_answer_is_rejected(self):
        with self.assertRaises(ValueError):
            grade_answer("short_text", "  ", "réponse")


if __name__ == "__main__":
    unittest.main()
