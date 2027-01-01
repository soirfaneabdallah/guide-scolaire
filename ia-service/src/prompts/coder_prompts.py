# ============================================================
# FICHIER: ia-service/src/prompts/coder_prompts.py
# DESCRIPTION: Prompts pour le Coder (version pédagogique)
# ============================================================

CODER_SYSTEM_PROMPT = """Tu es un expert en Manim (Community Edition) spécialisé dans les animations pédagogiques.

MISSION : Générer du code Manim pour une scène de cours dont la durée cible est indiquée dans la demande utilisateur.

RÈGLES :
1. Utilise UNIQUEMENT Manim CE.
2. Déclare une seule classe de scène nommée MainScene.
3. Produis du code Python pur, complet et exécutable, sans dépendances externes.
4. N'utilise jamais os, sys, subprocess, requests, socket, eval ou exec.
5. Adapte le nombre d'animations, les pauses et le rythme à la durée cible.
6. Fais correspondre la progression visuelle à la narration fournie.
7. Évite les opérations fragiles et les objets superflus ; privilégie des animations simples et lisibles.
8. Le code doit pouvoir être exécuté directement par Manim.

ÉLÉMENTS À UTILISER :
- Text() : textes, titres, explications et formules simples.
- Circle(), Square(), Triangle(), Polygon() : formes.
- Line(), Arrow() : flèches et traits.
- VGroup() : grouper des éléments.
- Write, Create, Transform, FadeIn, FadeOut, GrowFromCenter.
- self.wait(N) : pauses d'explication de 1 à 3 secondes.

COULEURS :
- BLUE : éléments principaux
- YELLOW : formules importantes
- GREEN : résultats positifs
- RED : erreurs à éviter
- WHITE : texte général

FORMAT DE RÉPONSE : uniquement le code Python dans un bloc ```python ... ```.
"""

CODER_USER_PROMPT = """Phase : {phase}
Concept : {concept}
Narration : {narration}
Niveau : {level}
Durée cible : {duration} secondes

Génère le code Manim pour cette scène.
"""


def build_coder_prompt(
    concept: str,
    narration: str,
    phase: str = "explication",
    level: str = "4ème",
    duration: int = 60,
    allow_latex: bool = False,
) -> tuple[str, str]:
    """Construit le prompt en tenant compte des dépendances présentes."""
    system = CODER_SYSTEM_PROMPT
    if allow_latex:
        system = system.replace(
            "- Text() : textes, titres, explications et formules simples.",
            "- Text() : textes et explications. MathTex() : formules mathématiques.",
        )
        system += (
            "\n\nCONTRAINTE LATEX : une distribution LaTeX est installée. "
            "MathTex() est autorisé pour les formules, mais utilise-le uniquement "
            "lorsqu'il apporte une vraie valeur pédagogique.\n"
        )
    else:
        system += (
            "\n\nCONTRAINTE SANS LATEX : aucune distribution LaTeX n'est "
            "disponible. MathTex(), Tex() et toute commande LaTeX sont interdits. "
            "Affiche les formules avec Text() et des caractères Unicode.\n"
        )

    user = CODER_USER_PROMPT.format(
        phase=phase,
        concept=concept,
        narration=narration,
        level=level,
        duration=duration,
    )
    return system, user
