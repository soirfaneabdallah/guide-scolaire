# ============================================================
# FICHIER: ia-service/src/api/routes/script.py
# DESCRIPTION: Génération de script + réponse IA + correction de scène
# ============================================================

from fastapi import APIRouter, HTTPException
from typing import Optional, List
import logging

from pydantic import BaseModel

from src.schemas.video_schemas import (
    ScriptRequest,
    ScriptResponse,
    Scene,
)
from src.services.script.planner import PlannerService
from src.services.script.narrator import NarratorService
from src.services.script.coder import CoderService
from src.services.llm.ollama_client import OllamaClient
logger = logging.getLogger(__name__)


# ============================================================
# ROUTER AVEC PREFIX /api/script
# ============================================================
# ⚠️ Le prefix est défini ICI. Dans main.py, on inclut SANS prefix.
# Toutes les routes ci-dessous commencent par /api/script.

router = APIRouter(prefix="/api/script", tags=["Script"])


# ============================================================
# SINGLETON QWEN (évite de recharger le modèle à chaque appel)
# ============================================================
# ⚠️ Le chargement de Qwen prend ~5-10 secondes. Sans ce cache,
# chaque question rechargerait le modèle — ce qui serait inutilisable.

_qwen_client = None


def _get_qwen():
    """Retourne le client Qwen (chargé une seule fois)."""
    global _qwen_client
    if _qwen_client is None:
        from src.services.llm.qwen import QwenLLM
        logger.info("🚀 [Qwen] Chargement initial du modèle (une seule fois)...")
        _qwen_client = QwenLLM()
        logger.info("✅ [Qwen] Modèle prêt et réutilisé pour les prochains appels")
    return _qwen_client


# ============================================================
# ROUTE 1 : GÉNÉRATION DE SCRIPT
# ============================================================

@router.post("/generate", response_model=ScriptResponse)
async def generate_script(request: ScriptRequest):
    """
    Génère un script pédagogique COMPLET (10-15 minutes).

    Pipeline :
    1. Planner → décompose en 10-15 scènes
    2. Narrator → génère la narration détaillée (100-200 mots/scène)
    3. Coder → génère le code Manim détaillé (45-90s/scène)
    """
    logger.info(f"📝 [Script] Demande : {request.prompt[:60]}...")

    try:
        # 1. Planner (10-15 scènes)
        planner = PlannerService()
        plan = await planner.plan(
            prompt=request.prompt,
            subject=request.subject or "Général",
            level=request.level,
            language=request.language,
            target_duration=request.target_duration,
        )

        if not plan.get("scenes"):
            return ScriptResponse(
                success=False,
                title=request.prompt[:80],
                error="Aucune scène générée",
            )

        # 2. Limiter le nombre de scènes et répartir la durée demandée.
        max_scene_count = max(1, request.target_duration // 15)
        scene_count = min(request.n_scenes, max_scene_count)
        planned_scenes = plan["scenes"][:scene_count]
        if not planned_scenes:
            return ScriptResponse(
                success=False,
                title=plan.get("title", request.prompt[:80]),
                error="Le plan ne contient aucune scène exploitable",
            )

        base_duration, extra_seconds = divmod(
            request.target_duration,
            len(planned_scenes),
        )

        # 3. Narrator + Coder pour chaque scène.
        narrator = NarratorService()
        coder = CoderService()

        scenes = []
        total_duration = 0

        for scene_index, scene_data in enumerate(planned_scenes):
            phase = scene_data.get("phase", "explication")

            # Distribuer la durée cible sur les scènes, sans créer de
            # scène inférieure à 15 secondes (la requête est bornée à 30 s).
            scene_duration = base_duration + (
                1 if scene_index < extra_seconds else 0
            )

            # Narration détaillée à la durée réelle de la scène.
            narration = await narrator.narrate(
                concept=scene_data.get("concept", request.prompt),
                title=scene_data.get("title", ""),
                phase=phase,
                level=request.level,
                narration_hint=scene_data.get("narration_hint", ""),
                duration=scene_duration,
                language=request.language,
            )

            # Code Manim adapté à la durée calculée.

            manim_code = await coder.code(
                concept=scene_data.get("concept", request.prompt),
                narration=narration,
                phase=phase,
                level=request.level,
                duration=scene_duration,
            )

            scene = Scene(
                id=f"scene_{scene_data.get('order', len(scenes) + 1)}",
                order=scene_data.get("order", len(scenes) + 1),
                title=scene_data.get("title", f"Scène {len(scenes) + 1}"),
                concept=scene_data.get("concept", request.prompt),
                manim_code=manim_code,
                narration=narration,
                estimated_duration=scene_duration,
            )
            scenes.append(scene)
            total_duration += scene_duration

        logger.info(
            f"✅ [Script] {len(scenes)} scènes, "
            f"{total_duration // 60}min {total_duration % 60}s"
        )

        return ScriptResponse(
            success=True,
            title=plan.get("title", request.prompt[:80]),
            description=plan.get("description"),
            scenes=scenes,
            total_duration=total_duration,
        )

    except Exception as e:
        logger.error(f"❌ [Script] Erreur : {e}")
        return ScriptResponse(
            success=False,
            title=request.prompt[:80],
            error=str(e),
        )


# ============================================================
# SCHÉMAS POUR LES 3 ROUTES DE COMMENTAIRES
# ============================================================

class AnswerQuestionRequest(BaseModel):
    script_id: str
    question: str
    video_title: str
    scenes: List[dict]  # [{index, title, narration, archetype}]


class AnswerQuestionResponse(BaseModel):
    answer: str


class IdentifySceneRequest(BaseModel):
    scenes: List[dict]  # [{index, title, narration}]
    report: str


class IdentifySceneResponse(BaseModel):
    scene_index: Optional[int] = None


class RegenerateSceneRequest(BaseModel):
    script_id: str
    scene_index: int
    scene: dict
    feedback: str
    video_title: str


class RegenerateSceneResponse(BaseModel):
    scene: dict


# ============================================================
# ROUTE 2 : RÉPONSE À UNE QUESTION (commentaires)
# ============================================================

@router.post("/answer", response_model=AnswerQuestionResponse)
async def answer_question(request: AnswerQuestionRequest):
    """
    Répond à une question posée en commentaire.

    Utilise Qwen (transformers local) si disponible, sinon fallback.
    """
    logger.info(
        f"🤖 [Answer] Question sur '{request.video_title}': "
        f"{request.question[:80]}"
    )

    question = request.question.strip()
    if not question:
        raise HTTPException(400, detail="Question vide")

    # Contexte : titres des scènes
    scene_titles = [
        s.get("title", "") for s in request.scenes if s.get("title")
    ]

    # ---- Tentative avec Qwen ----
    try:
        client = _get_qwen()

        # Construire le prompt pédagogique
        full_prompt = (
            f"Vidéo : {request.video_title}\n"
            f"Scènes : {', '.join(scene_titles)}\n\n"
            f"Question de l'élève : {question}\n\n"
            f"Réponds de manière pédagogique en 3-4 phrases maximum :"
        )

        system = (
            "Tu es un professeur particulier pour des élèves comoriens de 4ème. "
            "Tu réponds TOUJOURS en français, en 2-3 phrases courtes. "
            "Utilise un exemple concret quand c'est possible. "
            "Tutoie l'élève."
        )

        # ✅ BONNE MÉTHODE : generate(prompt, system_message=...) — SYNCHRONE
        answer = client.generate(
            prompt=full_prompt,
            system_message=system,
            max_new_tokens=256,
        )

        if answer and answer.strip():
            logger.info(f"✅ [Answer] Réponse Qwen ({len(answer)} car.)")
            return AnswerQuestionResponse(answer=answer.strip())
        else:
            logger.warning("⚠️ [Answer] Qwen a retourné une réponse vide")

    except Exception as e:
        logger.warning(f"⚠️ [Answer] Qwen indisponible: {e}", exc_info=True)

    # ---- Fallback (si Qwen échoue) ----
    fallback = (
        f"Bonne question ! Pour « {request.video_title} », "
        f"je te conseille de revoir attentivement les scènes : "
        f"{', '.join(scene_titles[:3])}. "
        f"Si tu as besoin de plus de détails, reformule ta question."
    )
    logger.info("⚠️ [Answer] Réponse fallback utilisée")
    return AnswerQuestionResponse(answer=fallback)


# ============================================================
# ROUTE 3 : IDENTIFIER LA SCÈNE CONCERNÉE PAR UN SIGNALEMENT
# ============================================================

@router.post("/identify-scene", response_model=IdentifySceneResponse)
async def identify_scene(request: IdentifySceneRequest):
    """
    Identifie la scène concernée par un signalement utilisateur.

    ⚠️ Matching lexical simple (sans LLM) pour l'instant.
    """
    logger.info(f"🔍 [Identify] Signalement : {request.report[:80]}")

    report_lower = request.report.lower()
    report_words = {w for w in report_lower.split() if len(w) > 3}

    best_idx = None
    best_score = 0

    for scene in request.scenes:
        idx = scene.get("index")
        title = (scene.get("title") or "").lower()
        narration = (scene.get("narration") or "").lower()

        text = f"{title} {narration}"
        text_words = {w for w in text.split() if len(w) > 3}

        overlap = len(report_words & text_words)
        if overlap > best_score:
            best_score = overlap
            best_idx = idx

    if best_score < 2:
        logger.warning("⚠️ [Identify] Signalement trop vague")
        return IdentifySceneResponse(scene_index=None)

    logger.info(f"✅ [Identify] Scène {best_idx} (score={best_score})")
    return IdentifySceneResponse(scene_index=best_idx)


# ============================================================
# ROUTE 4 : RÉGÉNÉRER UNE SCÈNE AVEC FEEDBACK
# ============================================================

@router.post("/regenerate-scene", response_model=RegenerateSceneResponse)
async def regenerate_scene(request: RegenerateSceneRequest):
    """
    Régénère une scène en tenant compte du feedback utilisateur.

    ⚠️ Version simple : améliore la narration avec le feedback.
    À remplacer par un vrai appel LLM plus tard.
    """
    logger.info(
        f"🔧 [Regenerate] Scène {request.scene_index} "
        f"de '{request.video_title}'"
    )

    scene = dict(request.scene)
    idx = request.scene_index

    old_narration = scene.get("narration", "")
    feedback = request.feedback.strip()

    # Marquer la scène comme corrigée
    scene["title"] = f"{scene.get('title', 'Scène')} (corrigée)"
    scene["narration"] = (
        f"{old_narration}\n\n"
        f"Note : Suite à un retour d'élève ({feedback[:80]}), "
        f"cette explication a été revue pour plus de clarté."
    )
    scene["class_name"] = scene.get("class_name") or f"Scene{idx:02d}"

    logger.info(f"✅ [Regenerate] Scène {idx} mise à jour")
    return RegenerateSceneResponse(scene=scene)

class AnalyzeTopicRequest(BaseModel):
    topic: str
    level: str = "4ème"


@router.post("/analyze-topic")
async def analyze_topic(request: AnalyzeTopicRequest):
        """
        Analyse un sujet pour préparer la génération de vidéo.
        """
        logger.info(f"🧠 [Analyze] Sujet : {request.topic[:80]}")

        system = """Tu es un expert pédagogique.

    Analyse ce sujet et réponds UNIQUEMENT en JSON valide :
    {
    "subject": "<matière>",
    "notion": "<notion précise>",
    "concepts": ["<concept 1>", "<concept 2>", ...],
    "questions": [
        {
        "id": "aspect",
        "question": "Quel aspect veux-tu approfondir ?",
        "options": ["Démonstration", "Applications pratiques", "Exercices"],
        "default_index": 1
        },
        {
        "id": "style",
        "question": "Tu préfères :",
        "options": ["Des exemples concrets", "Des formules"],
        "default_index": 0
        },
        {
        "id": "experience",
        "question": "As-tu déjà vu ce sujet ?",
        "options": ["Non, jamais", "Oui, mais je n'ai pas compris", "Oui, je veux réviser"],
        "default_index": 1
        }
    ]
    }

    N'invente pas d'options farfelues. Les options doivent être :
    - Adaptées au sujet
    - Pertinentes pour un élève comorien de {level}
    - Courtes (max 40 caractères)"""

        user = f"Sujet : {request.topic}\nNiveau : {request.level}"

        llm = OllamaClient()
        response = await llm.complete(
            system=system,
            user=user,
            max_tokens=800,
        )

        if not response:
            # Fallback générique
            return {
                "subject": "Général",
                "notion": request.topic,
                "concepts": [],
                "questions": [
                    {
                        "id": "aspect",
                        "question": "Quel aspect veux-tu approfondir ?",
                        "options": ["Définition", "Exemples", "Exercices"],
                        "default_index": 1,
                    },
                ],
            }

        # Extraire le JSON
        import json
        import re
        match = re.search(r'\{.*\}', response, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except Exception as e:
                logger.error(f"❌ JSON invalide: {e}")

        # Fallback
        return {
            "subject": "Général",
            "notion": request.topic,
            "concepts": [],
            "questions": [],
        }