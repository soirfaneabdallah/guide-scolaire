# ============================================================
# FICHIER: ia-service/src/api/routes/routes.py
# DESCRIPTION: Routes de tutorat et de préparation pédagogique
# ============================================================

import logging
import os
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from src.prompts import build_prompt, build_video_prompt
from src.services.llm.ollama_client import OllamaClient
from src.api.security import require_internal_service_token

logger = logging.getLogger(__name__)
router = APIRouter()


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=8000)
    level: str = Field(default="3ème", max_length=40)
    subject: Optional[str] = Field(default=None, max_length=100)
    history: list[dict[str, str]] = Field(default_factory=list, max_length=20)
    session_id: Optional[str] = Field(default=None, max_length=128)
    turn_number: int = Field(default=1, ge=1, le=10000)


class AskResponse(BaseModel):
    response: str
    intent: str
    subject: str
    wants_video: bool = False
    concept: Optional[str] = None
    needs_video_generation: bool = False
    video_prompt: Optional[str] = None
    model_used: str = "ollama"


class VideoRequest(BaseModel):
    concept: str = Field(min_length=3, max_length=1000)
    level: str = Field(default="3ème", max_length=40)
    subject: Optional[str] = Field(default=None, max_length=100)
    duration_sec: int = Field(default=90, ge=30, le=600)
    history: list[dict[str, str]] = Field(default_factory=list, max_length=20)


def _clean_history(history: list[dict[str, str]]) -> list[dict[str, str]]:
    """Keep a bounded, role-checked conversation context."""
    cleaned = []
    for message in history[-10:]:
        role = message.get("role", "")
        content = (message.get("content") or "").strip()
        if role in {"user", "assistant"} and content:
            cleaned.append({"role": role, "content": content[:2000]})
    return cleaned


def _video_intent(question: str) -> dict:
    """Detect explicit video creation requests; learning verbs alone do not count."""
    normalized = question.casefold()
    explicit_media = bool(
        re.search(r"\b(vidéo|video|animation|animé|animée|simulation)\b", normalized)
    )
    creation_verb = bool(
        re.search(
            r"\b(génère|genere|crée|cree|produis|prépare|prepare|montre|visualise)\b",
            normalized,
        )
    )
    wants_video = explicit_media and creation_verb
    return {
        "wants_video": wants_video,
        "concept": question.strip() if wants_video else None,
        "confidence": 0.95 if wants_video else 0.0,
    }


@router.post("/ask", response_model=AskResponse, dependencies=[Depends(require_internal_service_token)])
async def ask(request: AskRequest):
    """Answer a learner with the configured Ollama model.

    The endpoint never substitutes a canned phrase for a missing model
    response. A dependency failure is explicit, so the application can show
    a retry state rather than store fabricated educational content.
    """
    question = request.question.strip()
    history = _clean_history(request.history)
    history_lines = []
    for message in history[-8:]:
        role = "Élève" if message["role"] == "user" else "Tuteur"
        history_lines.append(f"{role}: {message['content'][:500]}")

    subject = (request.subject or "général").strip() or "général"
    system_prompt, user_prompt = build_prompt(
        question=question,
        level=request.level,
        subject=subject,
        history_summary="\n".join(history_lines),
        turn_number=request.turn_number,
    )

    llm = OllamaClient()
    response = await llm.complete(
        system=system_prompt,
        user=user_prompt,
        max_tokens=700,
        temperature=0.25,
    )
    if not response or not response.strip():
        logger.error("Le modèle Ollama n'a pas produit de réponse pédagogique.")
        raise HTTPException(
            status_code=503,
            detail=(
                "Le tuteur pédagogique n'a pas produit de réponse. "
                "Vérifiez Ollama et le modèle configuré."
            ),
        )

    video_intent = _video_intent(question)
    video_prompt = None
    if video_intent["wants_video"]:
        _, video_prompt = build_video_prompt(
            conversation_history=history,
            concept=question,
            level=request.level,
            subject=subject,
            duration_sec=90,
        )

    return AskResponse(
        response=response.strip(),
        intent=question,
        subject=subject,
        wants_video=video_intent["wants_video"],
        concept=video_intent["concept"],
        needs_video_generation=video_intent["wants_video"],
        video_prompt=video_prompt,
        model_used=llm.active_model,
    )


@router.post("/video_prompt", dependencies=[Depends(require_internal_service_token)])
async def generate_video_prompt(request: VideoRequest):
    """Build the educational prompt passed to the video-script generator."""
    system_prompt, user_prompt = build_video_prompt(
        conversation_history=_clean_history(request.history),
        concept=request.concept.strip(),
        level=request.level,
        subject=request.subject or "général",
        duration_sec=request.duration_sec,
    )
    return {
        "system_prompt": system_prompt,
        "user_prompt": user_prompt,
        "concept": request.concept.strip(),
        "level": request.level,
        "subject": request.subject or "général",
        "duration_seconds": request.duration_sec,
    }


@router.get("/test", dependencies=[Depends(require_internal_service_token)])
async def test():
    return {"message": "API IA opérationnelle"}


@router.get("/status", dependencies=[Depends(require_internal_service_token)])
async def status():
    """Readiness and configured model status."""
    llm = OllamaClient()
    model_ready = await llm.check_health()
    return {
        "status": "ok" if model_ready else "degraded",
        "provider": llm.PROVIDER,
        "model": llm.active_model,
        "model_ready": model_ready,
    }


@router.get("/health", dependencies=[Depends(require_internal_service_token)])
async def health():
    """Liveness probe: the IA API process is running."""
    return {"status": "ok", "service": "ia-service"}


@router.get("/ready", dependencies=[Depends(require_internal_service_token)])
async def ready():
    """Readiness probe: the API and configured model are usable."""
    llm = OllamaClient()
    if not await llm.check_health():
        raise HTTPException(
            status_code=503,
            detail="Ollama ou le modèle configuré n'est pas prêt.",
        )
    return {"status": "ready", "provider": llm.PROVIDER, "model": llm.active_model}


@router.post("/clear", dependencies=[Depends(require_internal_service_token)])
async def clear_session(request: dict):
    """Compatibility endpoint; conversation state is persisted by the backend."""
    session_id = str(request.get("session_id") or "").strip()
    return {
        "message": "Le service IA est sans état conversationnel.",
        "session_id": session_id or None,
    }


@router.post("/rag/search", dependencies=[Depends(require_internal_service_token)])
async def rag_search(request: dict):
    """Fail closed until a curated, indexed and source-attributed corpus exists."""
    query = str(request.get("query") or "").strip()
    if not query:
        raise HTTPException(status_code=422, detail="Une requête documentaire est requise.")
    raise HTTPException(
        status_code=503,
        detail=(
            "La recherche documentaire vérifiée n'est pas encore configurée. "
            "Aucune source fictive ne sera retournée."
        ),
    )
