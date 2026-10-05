from app.core.database import SessionLocal
from app.models.video_script import VideoScript

db = SessionLocal()
script = db.query(VideoScript).order_by(VideoScript.created_at.desc()).first()
print(f"Créé le : {script.created_at}")
print(f"Miniature : {script.thumbnail_url}")