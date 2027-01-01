# ============================================================
# FICHIER: backend/app/core/paths.py
# DESCRIPTION: Chemins absolus et configurables des médias
# ============================================================

from pathlib import Path

from .config import settings

# Racine du backend
BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent

# En production, MEDIA_ROOT doit pointer vers un volume persistant monté.
# En local, les anciens chemins sont conservés pour ne pas perdre les fichiers
# déjà présents dans backend/uploads et backend/storage/videos.
if settings.MEDIA_ROOT:
    MEDIA_ROOT = Path(settings.MEDIA_ROOT).expanduser().resolve()
    UPLOADS_DIR = MEDIA_ROOT / "uploads"
    VIDEO_STORAGE_DIR = MEDIA_ROOT / "videos"
else:
    MEDIA_ROOT = BACKEND_ROOT
    UPLOADS_DIR = BACKEND_ROOT / "uploads"
    VIDEO_STORAGE_DIR = BACKEND_ROOT / "storage" / "videos"

THUMBNAILS_DIR = UPLOADS_DIR / "thumbnails"
COVERS_DIR = UPLOADS_DIR / "covers"
# PDFs are private learning documents and must never live under /uploads.
PDFS_DIR = MEDIA_ROOT / "private-pdfs"
LEGACY_PDFS_DIR = UPLOADS_DIR / "pdfs"


def ensure_upload_dirs() -> None:
    """Create all configured media directories if they do not exist."""
    for directory in (
        UPLOADS_DIR,
        THUMBNAILS_DIR,
        COVERS_DIR,
        PDFS_DIR,
        LEGACY_PDFS_DIR,
        VIDEO_STORAGE_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)


# Create storage directories on import so upload and worker code share a
# deterministic absolute path regardless of their current working directory.
ensure_upload_dirs()
