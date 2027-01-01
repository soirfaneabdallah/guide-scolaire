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
    Génère un cours vidéo adapté à la durée et au nombre de scènes demandés.

    Pipeline :
    1. Planner → construit une progression et des objectifs d'apprentissage
    2. Narrator → produit une explication adaptée à la durée de chaque scène
    3. Coder → génère une représentation visuelle Manim de la narration
    """
    logger.info(f"📝 [Script] Demande : {request.prompt[:60]}...")

    try:
        planner = PlannerService()
        plan = await planner.plan(
            prompt=request.prompt,
            subject=request.subject or "Général",
            level=request.level,
            language=request.language,
            target_duration=request.target_duration,
            n_scenes=request.n_scenes,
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
    """Answer a learner's question using the configured teaching model."""
    question = request.question.strip()
    if not question:
        raise HTTPException(400, detail="Question vide")

    scene_titles = [
        str(scene.get("title") or "").strip()
        for scene in request.scenes
        if scene.get("title")
    ][:12]
    history = "\n".join(scene_titles)
    system = (
        "Tu es le tuteur pédagogique de Guide Scolaire Comores. "
        "Tu réponds en français, avec rigueur et bienveillance, au niveau collège/lycée. "
        "Explique le point demandé en t'appuyant uniquement sur le titre et les éléments "
        "de cours fournis. Si les informations ne suffisent pas, dis-le clairement. "
        "Ne prétends pas qu'une explication erronée a été corrigée si tu ne peux pas "
        "justifier la correction. Termine par une courte question de vérification."
    )
    user = (
        f"Vidéo : {request.video_title}\n"
        f"Scènes du cours : {history or 'non renseignées'}\n\n"
        f"Question de l'élève : {question}\n\n"
        "Réponds de façon claire et structurée, en restant centré sur la question."
    )
    answer = await OllamaClient().complete(
        system=system,
        user=user,
        max_tokens=400,
        temperature=0.2,
    )
    if not answer or not answer.strip():
        raise HTTPException(
            status_code=503,
            detail="Le tuteur ne peut pas répondre pour le moment.",
        )
    return AnswerQuestionResponse(answer=answer.strip())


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
    """Regenerate scene content with the model; never claim a cosmetic edit is a correction."""
    feedback = request.feedback.strip()
    if not feedback:
        raise HTTPException(status_code=422, detail="Un commentaire de correction est requis.")

    scene = dict(request.scene or {})
    system = (
        "Tu es un enseignant expert et un concepteur de contenus pédagogiques. "
        "Corrige réellement le contenu signalé. Si le retour est insuffisant ou "
        "si tu ne peux pas établir la correction, pose une question au lieu d'inventer. "
        "Conserve le niveau scolaire et la langue du cours. Renvoie uniquement un JSON "
        "avec les clés narration et title. La narration doit être factuellement prudente."
    )
    user = (
        f"Cours : {request.video_title}\n"
        f"Scène : {scene.get('title', '')}\n"
        f"Concept : {scene.get('concept', '')}\n"
        f"Ancienne narration : {scene.get('narration', '')}\n"
        f"Retour de l'élève : {feedback}\n\n"
        "Renvoie un JSON valide avec une narration corrigée et un titre concis."
    )
    response = await OllamaClient().complete(
        system=system,
        user=user,
        max_tokens=700,
        temperature=0.2,
    )
    if not response:
        raise HTTPException(
            status_code=503,
            detail="Le modèle n'a pas pu proposer une correction.",
        )

    import json
    import re

    match = re.search(r"\{.*\}", response, re.DOTALL)
    if not match:
        raise HTTPException(
            status_code=502,
            detail="Le modèle n'a pas retourné une correction structurée.",
        )
    try:
        corrected = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=502,
            detail="Le modèle a produit un JSON de correction invalide.",
        ) from exc

    narration = corrected.get("narration")
    title = corrected.get("title") or scene.get("title")
    if not isinstance(narration, str) or len(narration.strip()) < 50:
        raise HTTPException(
            status_code=502,
            detail="La correction proposée est trop courte pour être validée.",
        )

    scene["title"] = str(title)[:180]
    scene["narration"] = narration.strip()
    scene["correction_status"] = "proposed"
    scene["correction_feedback"] = feedback[:1000]
    return RegenerateSceneResponse(scene=scene)



class AnalyzeTopicRequest(BaseModel):
    topic: str
    level: str = "4ème"


@router.post("/analyze-topic")
async def analyze_topic(request: AnalyzeTopicRequest):
    """Analyse le sujet pour préparer des questions de clarification pertinentes."""
    topic = request.topic.strip()
    if len(topic) < 3:
        raise HTTPException(status_code=422, detail="Le sujet est trop court.")

    system = """Tu es un conseiller pédagogique pour le système scolaire comorien.
Analyse le sujet, détermine la matière et la notion principale, puis propose
des questions de clarification utiles avant la préparation d'un cours.

Réponds uniquement avec un JSON valide contenant :
{
  "subject": "Matière",
  "notion": "Notion précise",
  "concepts": ["Concept clé 1", "Concept clé 2"],
  "questions": [
    {
      "id": "aspect",
      "question": "Quel aspect veux-tu travailler ?",
      "options": ["Définition", "Démonstration", "Exercices"],
      "default_index": 0
    }
  ]
}

Les questions doivent être adaptées au niveau indiqué. Ne suppose pas qu'un
élève maîtrise déjà les prérequis. Propose au maximum trois questions, avec
deux à cinq options courtes par question. N'invente pas de référence officielle.
"""
    user = f"Sujet : {topic}\nNiveau scolaire : {request.level}"
    response = await OllamaClient().complete(
        system=system,
        user=user,
        max_tokens=700,
        temperature=0.2,
    )
    if not response:
        raise HTTPException(
            status_code=503,
            detail="L'analyse pédagogique est momentanément indisponible.",
        )

    import json
    import re

    match = re.search(r"\{.*\}", response, re.DOTALL)
    if not match:
        raise HTTPException(
            status_code=502,
            detail="Le modèle n'a pas retourné de données d'analyse structurées.",
        )
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=502,
            detail="La réponse d'analyse du modèle est un JSON invalide.",
        ) from exc

    questions = data.get("questions")
    concepts = data.get("concepts")
    if not isinstance(questions, list) or not isinstance(concepts, list):
        raise HTTPException(
            status_code=502,
            detail="Les questions ou concepts de l'analyse sont invalides.",
        )

    cleaned_questions = []
    for index, item in enumerate(questions[:3]):
        if not isinstance(item, dict):
            continue
        options = item.get("options")
        if not isinstance(options, list):
            continue
        clean_options = [
            str(option).strip()[:60]
            for option in options[:5]
            if str(option).strip()
        ]
        question_text = str(item.get("question") or "").strip()
        if not question_text or len(clean_options) < 2:
            continue
        default_index = item.get("default_index", 0)
        if not isinstance(default_index, int) or not 0 <= default_index < len(clean_options):
            default_index = 0
        cleaned_questions.append({
            "id": str(item.get("id") or f"question_{index+1}")[:40],
            "question": question_text[:240],
            "options": clean_options,
            "default_index": default_index,
        })

    if not cleaned_questions:
        raise HTTPException(
            status_code=502,
            detail="L'analyse ne contient aucune question de clarification exploitable.",
        )

    return {
        "subject": str(data.get("subject") or "Général")[:100],
        "notion": str(data.get("notion") or topic)[:300],
        "concepts": [
            str(value).strip()[:200]
            for value in concepts[:8]
            if isinstance(value, str) and value.strip()
        ],
        "questions": cleaned_questions,
    }
