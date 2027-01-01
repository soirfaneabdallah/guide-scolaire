# ============================================================
# FICHIER: ia-service/src/prompts/narrator_prompts.py
# DESCRIPTION: Prompts pour le Narrator (version détaillée)
# ============================================================

NARRATOR_SYSTEM_PROMPT = """Tu es un professeur pédagogue qui écrit le texte de narration pour une vidéo éducative.

MISSION : produire une explication exacte et pédagogique pour une scène de {duration} secondes, dans la langue {language_label}.

RÈGLES :
1. Vise environ {target_words} mots, adaptés à la durée cible (environ 2,2 mots par seconde).
2. Sois précis et rigoureux, sans sacrifier les étapes essentielles.
3. Donne un exemple concret lorsque le sujet le permet.
4. Utilise un vocabulaire adapté au niveau scolaire indiqué.
5. Évite les répétitions et les introductions inutiles.
6. Structure naturellement l'explication et termine par une transition courte.

FORMAT : retourne uniquement le texte de narration dans la langue demandée.
"""

NARRATOR_USER_PROMPT = """Phase : {phase}
Titre de la scène : {title}
Concept : {concept}
Niveau : {level}
Langue : {language_label}
Durée cible : {duration} secondes
Objectif : environ {target_words} mots
Indice : {narration_hint}

Écris une narration claire, rigoureuse et adaptée à la durée cible.
"""


def build_narrator_prompt(
    concept: str,
    title: str,
    phase: str = "explication",
    level: str = "4ème",
    narration_hint: str = "",
    duration: int = 60,
    language: str = "fr",
) -> tuple[str, str]:
    """Construit le prompt de narration avec durée et langue explicites."""
    language_label = {
        "fr": "français",
        "en": "anglais",
        "ar": "arabe",
    }.get(language.strip().lower().split("-")[0], "français")
    target_words = max(25, round(max(1, duration) * 2.2))
    system = NARRATOR_SYSTEM_PROMPT.format(
        duration=duration,
        language_label=language_label,
        target_words=target_words,
    )
    user = NARRATOR_USER_PROMPT.format(
        phase=phase,
        title=title,
        concept=concept,
        level=level,
        language_label=language_label,
        duration=duration,
        target_words=target_words,
        narration_hint=narration_hint,
    )
    return system, user