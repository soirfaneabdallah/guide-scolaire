"""
Prépare les MP4 manquants des vidéos historiques.

À exécuter depuis le dossier backend :
    python -m scripts.backfill_video_mp4 --script-id <ID>
    python -m scripts.backfill_video_mp4 --dry-run
    python -m scripts.backfill_video_mp4

Ce traitement utilise TTS, Manim et FFmpeg hors du parcours de lecture.
Les fichiers sont publiés atomiquement après validation du rendu complet.
"""

import argparse
import asyncio
import logging
import uuid

from app.core.database import SessionLocal
from app.core.paths import VIDEO_STORAGE_DIR
from app.models.video_script import VideoScript
from app.services.video.stream_renderer import StreamRenderer

logger = logging.getLogger("video_backfill")


async def _prepare_script(
    renderer: StreamRenderer,
    script: VideoScript,
    force: bool = False,
) -> str:
    scenes = script.scenes or []
    if not scenes:
        return "ignorée : aucune scène enregistrée"

    filename = StreamRenderer.cache_key(script.id, scenes)
    final_path = VIDEO_STORAGE_DIR / filename

    if final_path.is_file() and final_path.stat().st_size > 0 and not force:
        return "déjà prête"

    temporary_path = VIDEO_STORAGE_DIR / (
        f".{script.id}.{uuid.uuid4().hex}.part.mp4"
    )

    try:
        success = await renderer.render_video_to_file(
            script_id=script.id,
            scenes=scenes,
            output_path=str(temporary_path),
            language=script.language or "fr",
        )
        if (
            not success
            or not temporary_path.is_file()
            or temporary_path.stat().st_size <= 0
        ):
            raise RuntimeError("Le rendu n'a pas produit de MP4 exploitable.")

        temporary_path.replace(final_path)
        return f"préparée ({final_path.stat().st_size} octets)"
    finally:
        try:
            temporary_path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Impossible de supprimer le temporaire %s", temporary_path)


async def _run(args: argparse.Namespace) -> int:
    db = SessionLocal()
    try:
        query = db.query(VideoScript)
        if args.script_id:
            query = query.filter(VideoScript.id == args.script_id)
        query = query.order_by(VideoScript.created_at.asc())
        if args.limit:
            query = query.limit(args.limit)

        scripts = query.all()
        if not scripts:
            logger.error("Aucune vidéo trouvée pour les critères demandés.")
            return 1

        logger.info("%s vidéo(s) à examiner.", len(scripts))
        renderer = StreamRenderer()
        failures = 0

        for index, script in enumerate(scripts, start=1):
            filename = StreamRenderer.cache_key(script.id, script.scenes or [])
            target = VIDEO_STORAGE_DIR / filename
            if target.is_file() and target.stat().st_size > 0 and not args.force:
                logger.info("[%s/%s] %s — déjà prête", index, len(scripts), script.id)
                continue

            if args.dry_run:
                logger.info("[%s/%s] %s — MP4 manquant (simulation)", index, len(scripts), script.id)
                continue

            try:
                result = await _prepare_script(renderer, script, force=args.force)
                logger.info("[%s/%s] %s — %s", index, len(scripts), script.id, result)
            except Exception:
                failures += 1
                logger.exception(
                    "[%s/%s] Échec de préparation pour %s",
                    index,
                    len(scripts),
                    script.id,
                )

        logger.info(
            "Terminé : %s vidéo(s) examinée(s), %s échec(s).",
            len(scripts),
            failures,
        )
        return 1 if failures else 0
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Prépare les MP4 manquants des vidéos historiques."
    )
    parser.add_argument("--script-id", help="Ne préparer qu'une vidéo précise.")
    parser.add_argument("--limit", type=int, help="Limiter le nombre de vidéos.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Lister les vidéos à préparer sans lancer de rendu.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Régénérer également les MP4 déjà présents.",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    return asyncio.run(_run(args))


if __name__ == "__main__":
    raise SystemExit(main())
