# ============================================================
# FICHIER: backend/app/core/paths.py
# DESCRIPTION: Chemins absolus du projet
# ============================================================

from pathlib import Path

# Racine du projet backend
# __file__ = .../backend/app/core/paths.py
# .parent = .../backend/app/core/
# .parent.parent = .../backend/app/
# .parent.parent.parent = .../backend/
BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent

# Dossiers de stockage
UPLOADS_DIR = BACKEND_ROOT / "uploads"
THUMBNAILS_DIR = UPLOADS_DIR / "thumbnails"
COVERS_DIR = UPLOADS_DIR / "covers"
PDFS_DIR = UPLOADS_DIR / "pdfs"

# MP4 files are private application data and must not be exposed by /uploads.
VIDEO_STORAGE_DIR = BACKEND_ROOT / "storage" / "videos"

# Créer les dossiers au démarrage
def ensure_upload_dirs():
    """Crée les dossiers d'upload s'ils n'existent pas."""
    for d in [
        UPLOADS_DIR,
        THUMBNAILS_DIR,
        COVERS_DIR,
        PDFS_DIR,
        VIDEO_STORAGE_DIR,
    ]:
        d.mkdir(parents=True, exist_ok=True)


# Créer au moment de l'import
ensure_upload_dirs()