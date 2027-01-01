import unittest

from app.agent.routing import should_use_agent


class AgentRoutingTests(unittest.TestCase):
    def test_simple_question_uses_standard_llm(self):
        self.assertFalse(should_use_agent("Explique la photosynthèse."))

    def test_advanced_level_alone_does_not_trigger_agent(self):
        self.assertFalse(
            should_use_agent("Explique les suites numériques.", "Terminale")
        )

    def test_long_question_alone_does_not_trigger_agent(self):
        question = (
            "Je voudrais comprendre en détail comment fonctionne la mémoire "
            "dans un réseau de neurones et quelles sont ses limites pratiques."
        )
        self.assertFalse(should_use_agent(question))

    def test_explicit_multistep_request_triggers_agent(self):
        self.assertTrue(
            should_use_agent("Résous ce problème étape par étape.")
        )

    def test_research_with_sources_triggers_agent(self):
        self.assertTrue(
            should_use_agent("Fais une recherche documentaire et cherche des sources.")
        )

    def test_empty_question_does_not_trigger_agent(self):
        self.assertFalse(should_use_agent("   "))


if __name__ == "__main__":
    unittest.main()
