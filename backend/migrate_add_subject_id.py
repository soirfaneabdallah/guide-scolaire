#!/usr/bin/env python3
"""
Script pour générer les miniatures manquantes des vidéos existantes.

Usage :
    cd backend
    python scripts/generate_missing_thumbnails.py

Options :
    --limit N        : Limite à N vidéos
    --force          : Régénère même celles qui existent
    --dry-run        : Affiche ce qui serait fait (sans modifier)
"""

import asyncio
import sys
import argparse
from pathlib import Path

# Ajouter le dossier parent au path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.database import SessionLocal
from app.core.paths import THUMBNAILS_DIR
from app.models.video_script import VideoScript
from app.models.subject import Subject
from app.services.video.ia_service_client import IAServiceClient


async def generate_thumbnails(
    limit: int = None,
    force: bool = False,
    dry_run: bool = False,
):
    """
    Génère les miniatures pour les vidéos qui n'en ont pas.

    Args:
        limit: Nombre maximum de vidéos à traiter
        force: Si True, régénère même les miniatures existantes
        dry_run: Si True, n'effectue aucune modification
    """
    print("=" * 70)
    print("🖼️  GÉNÉRATION DES MINIATURES MANQUANTES")
    print("=" * 70)

    db = SessionLocal()
    try:
        # 1. Récupérer les scripts
        query = db.query(VideoScript)

        if not force:
            # Seulement ceux sans thumbnail
            query = query.filter(
                (VideoScript.thumbnail_url == None) |
                (VideoScript.thumbnail_url == "")
            )

        query = query.order_by(VideoScript.created_at.desc())

        if limit:
            query = query.limit(limit)

        scripts = query.all()

        if not scripts:
            print("✅ Aucune miniature à générer.")
            return

        print(f"📊 {len(scripts)} vidéo(s) à traiter")
        print()

        # 2. Traiter chaque script
        ia = IAServiceClient()
        success_count = 0
        error_count = 0

        for i, script in enumerate(scripts, 1):
            print(f"[{i}/{len(scripts)}] {script.title[:60]}")
            print(f"     ID : {script.id}")

            # Récupérer la matière
            subject_name = "Général"
            if script.subject_id:
                subject_obj = db.query(Subject).filter(
                    Subject.id == script.subject_id
                ).first()
                if subject_obj:
                    subject_name = subject_obj.name

            print(f"     Matière : {subject_name}")

            if dry_run:
                print(f"     [DRY-RUN] Serait généré")
                print()
                continue

            # Chemin de sortie
            thumbnail_filename = f"{script.id}.png"
            thumbnail_path = THUMBNAILS_DIR / thumbnail_filename

            # Appeler ia-service
            print(f"     🎨 Appel ia-service...")

            try:
                thumbnail_bytes = await ia.generate_thumbnail(
                    title=script.title,
                    subject=subject_name,
                    concept=script.title,
                )

                if not thumbnail_bytes:
                    print(f"     ❌ ia-service n'a pas retourné d'image")
                    error_count += 1
                    print()
                    continue

                # Sauvegarder
                thumbnail_path.write_bytes(thumbnail_bytes)

                # Mettre à jour la BDD
                script.thumbnail_url = (
                    f"/uploads/thumbnails/{thumbnail_filename}"
                )
                db.commit()

                size_ko = len(thumbnail_bytes) / 1024
                print(f"     ✅ Généré ({size_ko:.1f} Ko) → {thumbnail_path}")

                success_count += 1

            except Exception as e:
                print(f"     ❌ Erreur : {type(e).__name__}: {e}")
                error_count += 1

            print()

        # 3. Rapport final
        print("=" * 70)
        print("📊 RAPPORT FINAL")
        print("=" * 70)
        print(f"✅ Succès : {success_count}")
        print(f"❌ Erreurs : {error_count}")
        print(f"📁 Dossier : {THUMBNAILS_DIR}")
        print("=" * 70)

    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(
        description="Génère les miniatures manquantes."
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Nombre maximum de vidéos à traiter",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Régénère même les miniatures existantes",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Affiche ce qui serait fait (sans modifier)",
    )

    args = parser.parse_args()

    asyncio.run(generate_thumbnails(
        limit=args.limit,
        force=args.force,
        dry_run=args.dry_run,
    ))


if __name__ == "__main__":
    main()