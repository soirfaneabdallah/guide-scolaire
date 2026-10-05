# ============================================================
# FICHIER: backend/app/api/v1/routes/video_comments.py
# DESCRIPTION: Commentaires + réponse IA + correction scène
# ============================================================

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Optional
import logging

from ....core.database import get_db
from ....core.dependencies import get_current_active_user
from ....models.user import User
from ....models.video_script import VideoScript
from ....models.video_comment import VideoComment
from ....services.video.ia_service_client import IAServiceClient
from ....schemas.video_schemas import (
    CommentCreateRequest,
    CommentResponse,
    CommentCreateResponse,
    CommentListResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/videos", tags=["Video Comments"])


# ============================================================
# DÉTECTION DU TYPE DE COMMENTAIRE
# ============================================================

def _classify_comment(text: str) -> str:
    """Détecte : question | report | feedback."""
    t = text.lower().strip()

    report_keywords = [
        "erreur", "faux", "incorrect", "pas correct", "se trompe",
        "bug", "planté", "cassé", "incohérent", "hors sujet",
        "mal expliqué", "incompréhensible", "répète", "manque",
        "devrait être", "au lieu de", "corrige", "rectifie",
    ]
    question_keywords = [
        "pourquoi", "comment", "qu'est-ce", "quoi", "où",
        "quand", "qui", "combien", "explique", "peux-tu",
        "peut-on", "est-ce que", "je ne comprends pas",
        "je n'ai pas compris", "je comprends pas",
    ]

    if any(kw in t for kw in report_keywords):
        return "report"
    if any(kw in t for kw in question_keywords) or "?" in t:
        return "question"
    return "feedback"


# ============================================================
# 1️⃣ LISTER LES COMMENTAIRES (GET)
# ============================================================

@router.get("/{script_id}/comments", response_model=CommentListResponse)
async def list_comments(
    script_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Liste tous les commentaires d'une vidéo (racines + réponses)."""
    logger.info(f"💬 [Comments] Liste pour script={script_id}")

    video = db.query(VideoScript).filter(VideoScript.id == script_id).first()
    if not video:
        raise HTTPException(404, detail="Vidéo non trouvée")

    comments = (
        db.query(VideoComment)
        .filter(VideoComment.script_id == script_id)
        .order_by(VideoComment.created_at.desc())
        .all()
    )

    return CommentListResponse(
        comments=[
            CommentResponse(**c.to_dict(current_user_id=current_user.id))
            for c in comments
        ],
        total=len(comments),
    )


# ============================================================
# 2️⃣ CRÉER UN COMMENTAIRE (POST)
# ============================================================

@router.post(
    "/{script_id}/comments",
    response_model=CommentCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_comment(
    script_id: str,
    request: CommentCreateRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Crée un commentaire (persisté en BDD).

    - QUESTION → l'IA répond (persisté aussi).
    - SIGNALEMENT → la scène concernée est régénérée.
    """
    logger.info(f"💬 [Comment] user={current_user.id}, script={script_id}")

    # 1. Vérifier la vidéo
    video = db.query(VideoScript).filter(VideoScript.id == script_id).first()
    if not video:
        raise HTTPException(404, detail="Vidéo non trouvée")

    if not request.text.strip():
        raise HTTPException(400, detail="Commentaire vide")

    # 2. Classifier
    kind = _classify_comment(request.text)
    logger.info(f"💬 [Comment] Type détecté : {kind}")

    # 3. Persister le commentaire utilisateur
    user_comment = VideoComment(
        script_id=script_id,
        user_id=current_user.id,
        text=request.text.strip(),
        is_ai=False,
        parent_id=request.parent_id,
    )
    db.add(user_comment)
    db.commit()
    db.refresh(user_comment)

    logger.info(f"✅ [Comment] Persisté : {user_comment.id}")

    ai_response: Optional[CommentResponse] = None
    scene_regenerated = False
    scene_index: Optional[int] = None

    ia = IAServiceClient()

    # 4. Traiter selon le type
    if kind == "question":
        try:
            answer = await ia.answer_question(
                script_id=script_id,
                question=request.text,
                video_title=video.title,
                scenes=video.scenes or [],
            )
            if answer:
                ai_comment = VideoComment(
                    script_id=script_id,
                    user_id=None,
                    text=answer.strip(),
                    is_ai=True,
                    parent_id=user_comment.id,
                )
                db.add(ai_comment)
                db.commit()
                db.refresh(ai_comment)

                ai_response = CommentResponse(
                    **ai_comment.to_dict(current_user_id=current_user.id)
                )
                logger.info(f"🤖 [Comment] Réponse IA persistée")
        except Exception as e:
            logger.error(f"❌ [Comment] Erreur réponse IA: {e}", exc_info=True)

    elif kind == "report":
        try:
            idx = await ia.identify_scene(
                scenes=video.scenes or [],
                report=request.text,
            )

            if idx is not None and 0 <= idx < len(video.scenes or []):
                scenes = list(video.scenes or [])
                target_scene = scenes[idx]

                new_scene = await ia.regenerate_scene(
                    script_id=script_id,
                    scene_index=idx,
                    scene=target_scene,
                    feedback=request.text,
                    video_title=video.title,
                )

                if new_scene:
                    scenes[idx] = new_scene
                    video.scenes = scenes
                    db.commit()

                    scene_regenerated = True
                    scene_index = idx

                    # Marquer le commentaire utilisateur
                    user_comment.scene_regenerated = True
                    user_comment.scene_index = idx
                    db.commit()
                    db.refresh(user_comment)

                    # Persister la réponse IA
                    ai_comment = VideoComment(
                        script_id=script_id,
                        user_id=None,
                        text=(
                            f"Merci pour ton retour ! J'ai corrigé la scène "
                            f"« {target_scene.get('title', 'Sans titre')} »."
                        ),
                        is_ai=True,
                        parent_id=user_comment.id,
                        scene_regenerated=True,
                        scene_index=idx,
                    )
                    db.add(ai_comment)
                    db.commit()
                    db.refresh(ai_comment)

                    ai_response = CommentResponse(
                        **ai_comment.to_dict(current_user_id=current_user.id)
                    )
                    logger.info(f"🔧 [Comment] Scène {idx} régénérée")

                    # Purger le cache
                    try:
                        from ....services.video.stream_renderer import StreamRenderer
                        StreamRenderer.cleanup_cache(force=True)
                        logger.info("🧹 [Comment] Cache vidéo purgé")
                    except Exception as e:
                        logger.warning(f"⚠️ Purge cache échouée: {e}")
        except Exception as e:
            logger.error(f"❌ [Comment] Erreur correction scène: {e}", exc_info=True)

    # 5. Message
    if kind == "question" and ai_response:
        msg = "Question enregistrée, réponse de l'IA ci-dessous."
    elif kind == "report" and scene_regenerated:
        msg = "Signalement pris en compte, scène corrigée."
    elif kind == "report":
        msg = "Signalement enregistré, merci !"
    else:
        msg = "Commentaire publié."

    return CommentCreateResponse(
        comment=CommentResponse(
            **user_comment.to_dict(current_user_id=current_user.id)
        ),
        ai_response=ai_response,
        scene_regenerated=scene_regenerated,
        scene_index=scene_index,
        message=msg,
    )


# ============================================================
# 3️⃣ SUPPRIMER UN COMMENTAIRE (DELETE)
# ============================================================

@router.delete("/{script_id}/comments/{comment_id}")
async def delete_comment(
    script_id: str,
    comment_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Supprime un commentaire (l'auteur uniquement)."""
    logger.info(f"🗑️ [Comment] Suppression {comment_id} par user={current_user.id}")

    comment = db.query(VideoComment).filter(
        VideoComment.id == comment_id,
        VideoComment.script_id == script_id,
    ).first()

    if not comment:
        raise HTTPException(404, detail="Commentaire non trouvé")

    if comment.is_ai or comment.user_id != current_user.id:
        raise HTTPException(403, detail="Non autorisé")

    db.delete(comment)
    db.commit()

    return {"message": "Commentaire supprimé"}