import unittest

from src.prompts.prompt import PromptBuilder, PromptContext, QueryIntent


class TutorPromptSafetyTests(unittest.TestCase):
    def test_unknown_school_level_uses_neutral_profile(self):
        system_prompt, _ = PromptBuilder.build(
            PromptContext(
                question="Explique-moi les fractions.",
                level="Niveau non référencé",
                intent=QueryIntent.CONCEPT_EXPLAIN,
            )
        )
        self.assertIn("non précisé", system_prompt)
        self.assertIn("sans supposer", system_prompt)

    def test_prompt_does_not_claim_verified_comorian_curriculum_access(self):
        system_prompt, _ = PromptBuilder.build(
            PromptContext(
                question="Quel est le programme officiel ?",
                level="3ème",
            )
        )
        self.assertIn("Tu ne disposes pas automatiquement du programme officiel comorien", system_prompt)
        self.assertIn("N'invente jamais une source", system_prompt)

    def test_prompt_allows_progressive_tutoring_and_worked_examples(self):
        system_prompt, _ = PromptBuilder.build(
            PromptContext(
                question="Aide-moi à résoudre cette équation.",
                level="4ème",
            )
        )
        self.assertIn("indices progressifs", system_prompt)
        self.assertIn("solution complète et détaillée", system_prompt)


if __name__ == "__main__":
    unittest.main()
