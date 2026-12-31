"""Routing policy for choosing the stateful learning agent.

The ordinary chat path remains the default. LangGraph is reserved for requests
that explicitly require a multi-step research or tool workflow.
"""

import re


_AGENT_INTENT_PATTERNS = (
    r"\b(recherche approfondie|recherche documentaire|cherche des sources)\b",
    r"\b(compare|comparaison)\b.*\b(plusieurs|différents|differents|sources|documents)\b",
    r"\b(planifie|planifier|organise)\b.*\b(étapes|etapes|projet|séquence|sequence)\b",
    r"\b(plusieurs étapes|etape par etape|étape par étape|pas à pas|pas a pas)\b",
    r"\b(utilise les outils|utiliser les outils|exécute les outils|execute les outils)\b",
)


def should_use_agent(question: str, level: str = "3ème") -> bool:
    """Return True only when the request clearly needs a multi-step workflow.

    School level, question length, mathematical vocabulary, and ordinary
    requests to explain/calculate are not sufficient reasons to invoke an agent.
    """
    normalized = " ".join((question or "").casefold().split())
    if not normalized:
        return False
    return any(re.search(pattern, normalized) for pattern in _AGENT_INTENT_PATTERNS)
