# ============================================================
# FICHIER: backend/app/services/video/ia_service_client.py
# DESCRIPTION: Client HTTP vers ia-service (localhost:8002)
# ============================================================

import logging
from typing import Optional
from ...core.config import settings
import httpx

logger = logging.getLogger(__name__)\nINTERNAL_IA_HEADERS = {\"X-IA-Service-Token\": settings.IA_SERVICE_INTERNAL_TOKEN}


class IAServiceClient:
    """Client HTTP vers ia-service (localhost:8002)."""

    BASE_URL = (
        f"http://{settings.IA_SERVICE_HOSTPORT}".rstrip("/")
        if settings.IA_SERVICE_HOSTPORT
        else settings.IA_SERVICE_URL.rstrip("/")
    )

    # ============================================================
    # GÉNÉRATION DE SCRIPT COMPLET
    # ============================================================

    async def generate_script(
        self,
        prompt: str,
        duration_seconds: int = 180,
        n_scenes: int = 4,
        subject: str = "Général",
        level: str = "4ème",
        language: str = "fr",
    ) -> Optional[dict]:
        """
        Demande à ia-service de générer un script complet.

        Retourne :
            {
                "title": "...",
                "subject_hint": "...",
                "scenes": [
                    {
                        "index": 0,
                        "archetype": "title_card",
                        "title": "...",
                        "narration": "...",
                        "class_name": "Scene00",
                        "manim_code": "...",
                        "duration": 8.5,
                    },
                    ...
                ]
            }
        ou None en cas d'échec.
        """
        async with httpx.AsyncClient(timeout=3600.0) as client:
            try:
                resp = await client.post(
                    f"{self.BASE_URL}/api/script/generate",
                    json={
                        "prompt": prompt,
                        "subject": subject,
                        "level": level,
                        "language": language,
                        "target_duration": duration_seconds,
                        "n_scenes": n_scenes,
                    },
                    headers=INTERNAL_IA_HEADERS,
                )
                resp.raise_for_status()
                data = resp.json()
                logger.info(
                    f"✅ [IA] Script reçu : {len(data.get('scenes', []))} scènes"
                )
                return data
            except httpx.HTTPStatusError as e:
                logger.error(
                    f"❌ [IA] generate_script HTTP {e.response.status_code}: "
                    f"{e.response.text[:200]}"
                )
                return None
            except Exception as e:
                logger.error(f"❌ [IA] generate_script échoué: {e}")
                return None

    # ============================================================
    # SYNTHÈSE VOCALE (Edge TTS)
    # ============================================================

    async def synthesize_tts(self, text: str, lang: str = "fr") -> Optional[bytes]:
        """Synthétise la narration en audio (MP3 bytes)."""
        async with httpx.AsyncClient(timeout=3600.0) as client:
            try:
                resp = await client.post(
                    f"{self.BASE_URL}/api/tts/synthesize",
                    json={"text": text, "lang": lang},
                    headers=INTERNAL_IA_HEADERS,
                )
                resp.raise_for_status()
                return resp.content
            except httpx.HTTPStatusError as e:
                # Le corps de réponse FastAPI contient le détail de l'échec TTS.
                detail = e.response.text[:1000]
                logger.error(
                    "❌ [IA] synthesize_tts HTTP %s: %s",
                    e.response.status_code,
                    detail,
                )
                return None
            except httpx.RequestError as e:
                logger.error(
                    "❌ [IA] Service TTS inaccessible (%s): %s",
                    type(e).__name__,
                    e,
                )
                return None
            except Exception as e:
                logger.exception("❌ [IA] synthesize_tts erreur inattendue: %s", e)
                return None

    # ============================================================
    # RENDU MANIM → MP4
    # ============================================================

    async def render_manim(
        self,
        code: str,
        scene_name: str,
        quality: str = "l",
    ) -> Optional[bytes]:
        """Rend le code Manim en MP4 (bytes)."""
        async with httpx.AsyncClient(timeout=3600.0) as client:
            try:
                resp = await client.post(
                    f"{self.BASE_URL}/api/manim/render",
                    json={
                        "code": code,
                        "scene_name": scene_name,
                        "quality": quality,
                    },
                    headers={
                        "X-IA-Service-Token": settings.IA_SERVICE_INTERNAL_TOKEN,
                    },
                )
                resp.raise_for_status()
                return resp.content
            except httpx.HTTPStatusError as e:
                # Le service Manim renvoie le diagnostic du processus dans le
                # corps FastAPI (syntaxe Python, dépendance, moteur graphique,
                # FFmpeg, etc.). Ne pas le perdre : c'est la cause racine utile
                # lorsque le rendu échoue pendant la préparation d'une vidéo.
                detail = (e.response.text or "").strip()
                logger.error(
                    "❌ [IA] render_manim HTTP %s pour %s: %s",
                    e.response.status_code,
                    scene_name,
                    detail[:4000] or "(réponse sans détail)",
                )
                return None
            except httpx.RequestError as e:
                logger.error(
                    "❌ [IA] Service Manim inaccessible (%s): %s",
                    type(e).__name__,
                    e,
                )
                return None
            except Exception as e:
                logger.exception(
                    "❌ [IA] render_manim erreur inattendue pour %s: %s",
                    scene_name,
                    e,
                )
                return None

    # ============================================================
    # RÉPONSE À UNE QUESTION (commentaires)
    # ============================================================

    async def answer_question(
        self,
        script_id: str,
        question: str,
        video_title: str,
        scenes: list,
    ) -> Optional[str]:
        """
        Demande à l'IA de répondre à une question posée en commentaire.

        Contexte fourni :
        - Le titre de la vidéo
        - Les scènes (narration + titres) pour contexte
        - La question de l'utilisateur

        Retourne la réponse texte de l'IA, ou None en cas d'échec.
        """
        async with httpx.AsyncClient(timeout=3600.0) as client:
            try:
                # On n'envoie que le contexte utile (titres + narrations)
                # pour éviter de saturer le contexte LLM avec le code Manim.
                light_scenes = [
                    {
                        "index": s.get("index", i),
                        "title": s.get("title", ""),
                        "narration": s.get("narration", ""),
                        "archetype": s.get("archetype", "_generic"),
                    }
                    for i, s in enumerate(scenes)
                ]

                resp = await client.post(
                    f"{self.BASE_URL}/api/script/answer",
                    json={
                        "script_id": script_id,
                        "question": question,
                        "video_title": video_title,
                        "scenes": light_scenes,
                    },
                    headers=INTERNAL_IA_HEADERS,
                )
                resp.raise_for_status()
                data = resp.json()
                answer = data.get("answer")
                if answer:
                    logger.info(
                        f"✅ [IA] Réponse générée ({len(answer)} caractères)"
                    )
                return answer
            except httpx.HTTPStatusError as e:
                logger.error(
                    f"❌ [IA] answer_question HTTP {e.response.status_code}: "
                    f"{e.response.text[:200]}"
                )
                return None
            except Exception as e:
                logger.error(f"❌ [IA] answer_question échoué: {e}")
                return None

    # ============================================================
    # IDENTIFIER LA SCÈNE CONCERNÉE PAR UN SIGNALEMENT
    # ============================================================

    async def identify_scene(
        self,
        scenes: list,
        report: str,
    ) -> Optional[int]:
        """
        Demande à l'IA d'identifier la scène concernée par un signalement.

        Exemple :
        - Signalement : "La formule de Pythagore est fausse"
        - IA identifie : scène 2 ("Théorème de Pythagore")

        Retourne l'index de la scène (0-based), ou None si incertain.
        """
        async with httpx.AsyncClient(timeout=3600.0) as client:
            try:
                light_scenes = [
                    {
                        "index": s.get("index", i),
                        "title": s.get("title", ""),
                        "narration": s.get("narration", ""),
                    }
                    for i, s in enumerate(scenes)
                ]

                resp = await client.post(
                    f"{self.BASE_URL}/api/script/identify-scene",
                    json={
                        "scenes": light_scenes,
                        "report": report,
                    },
                    headers=INTERNAL_IA_HEADERS,
                )
                resp.raise_for_status()
                data = resp.json()
                idx = data.get("scene_index")
                if idx is not None:
                    logger.info(f"✅ [IA] Scène identifiée : {idx}")
                else:
                    logger.warning("⚠️ [IA] Aucune scène identifiée pour le signalement")
                return idx
            except httpx.HTTPStatusError as e:
                logger.error(
                    f"❌ [IA] identify_scene HTTP {e.response.status_code}: "
                    f"{e.response.text[:200]}"
                )
                return None
            except Exception as e:
                logger.error(f"❌ [IA] identify_scene échoué: {e}")
                return None

    # ============================================================
    # RÉGÉNÉRER UNE SCÈNE AVEC FEEDBACK
    # ============================================================

    async def regenerate_scene(
        self,
        script_id: str,
        scene_index: int,
        scene: dict,
        feedback: str,
        video_title: str,
    ) -> Optional[dict]:
        """
        Demande à l'IA de régénérer une scène spécifique avec un feedback.

        Contexte fourni :
        - La scène actuelle (narration + code Manim)
        - Le feedback utilisateur
        - Le titre de la vidéo

        Retourne la nouvelle scène (au format identique à celle d'origine),
        ou None en cas d'échec.
        """
        async with httpx.AsyncClient(timeout=3600.0) as client:
            try:
                resp = await client.post(
                    f"{self.BASE_URL}/api/script/regenerate-scene",
                    json={
                        "script_id": script_id,
                        "scene_index": scene_index,
                        "scene": scene,
                        "feedback": feedback,
                        "video_title": video_title,
                    },
                    headers=INTERNAL_IA_HEADERS,
                )
                resp.raise_for_status()
                data = resp.json()
                new_scene = data.get("scene")
                if new_scene:
                    logger.info(
                        f"✅ [IA] Scène {scene_index} régénérée "
                        f"({len(new_scene.get('manim_code', ''))} car. de code)"
                    )
                return new_scene
            except httpx.HTTPStatusError as e:
                logger.error(
                    f"❌ [IA] regenerate_scene HTTP {e.response.status_code}: "
                    f"{e.response.text[:200]}"
                )
                return None
            except Exception as e:
                logger.error(f"❌ [IA] regenerate_scene échoué: {e}")
                return None
    async def generate_thumbnail(
            self,
            title: str,
            subject: str,
            concept: str,
        ) -> Optional[bytes]:
            """Demande à ia-service de générer une miniature (PNG bytes)."""
            async with httpx.AsyncClient(timeout=180.0) as client:
                try:
                    resp = await client.post(
                        f"{self.BASE_URL}/api/thumbnail/generate",
                        json={
                            "title": title,
                            "subject": subject,
                            "concept": concept,
                        },
                        headers=INTERNAL_IA_HEADERS,
                    )
                    resp.raise_for_status()
                    logger.info(f"✅ [IA] Miniature reçue ({len(resp.content)} octets)")
                    return resp.content
                except Exception as e:
                    logger.error(f"❌ [IA] generate_thumbnail: {type(e).__name__}: {e}")
                    return None
    async def analyze_topic(
        self,
        topic: str,
        level: str = "4ème",
    ) -> Optional[dict]:
        """Analyse un sujet via ia-service."""
        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                resp = await client.post(
                    f"{self.BASE_URL}/api/script/analyze-topic",
                    json={"topic": topic, "level": level},
                    headers=INTERNAL_IA_HEADERS,
                )
                resp.raise_for_status()
                return resp.json()
            except Exception as e:
                logger.error(f"❌ [IA] analyze_topic: {type(e).__name__}: {e}")
                return None