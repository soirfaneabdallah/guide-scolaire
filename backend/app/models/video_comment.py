# backend/app/models/video_comment.py
# DESCRIPTION: Modèle pour les commentaires sur les vidéos

from sqlalchemy import (
    Column, String, Integer, Boolean, DateTime, Text, ForeignKey
)
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid

from ..core.database import Base


class VideoComment(Base):
    """Commentaire sur une vidéo. Peut être utilisateur ou IA."""

    __tablename__ = "video_comments"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    script_id = Column(
        String,
        ForeignKey("video_scripts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,   # null pour les réponses IA
        index=True,
    )

    # Contenu
    text = Column(Text, nullable=False)
    is_ai = Column(Boolean, default=False, nullable=False)
    parent_id = Column(
        String,
        ForeignKey("video_comments.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    # Métadonnées
    likes = Column(Integer, default=0, nullable=False)
    scene_regenerated = Column(Boolean, default=False, nullable=False)
    scene_index = Column(Integer, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
    )

    # ============================================================
    # RELATIONS
    # ============================================================
    # ⚠️ Le cascade delete-orphan doit être déclaré sur le côté "one"
    # (le parent), pas sur le côté "many" (l'enfant).
    # On le met donc sur `replies` via `backref`, et pas sur `parent`.

    user = relationship("User", backref="video_comments")

    # `parent` est le côté "many-to-one" : chaque commentaire a UN parent.
    # Pas de cascade ici.
    parent = relationship(
        "VideoComment",
        remote_side=[id],
        backref="replies",   # ← `replies` devient le côté "one-to-many"
        foreign_keys=[parent_id],
    )

    # ============================================================
    # SÉRIALISATION
    # ============================================================

   # backend/app/models/video_comment.py

    def to_dict(self, current_user_id: int | None = None) -> dict:
        author_name = "Anonyme"
        avatar_initials = "?"
        avatar_url = None

        if self.is_ai:
            author_name = "Assistant IA"
            avatar_initials = "AI"
        elif self.user:
            first = self.user.first_name or ""
            last = self.user.last_name or ""
            author_name = f"{first} {last}".strip() or self.user.email or "Utilisateur"
            avatar_initials = (first[:1] + last[:1]).upper() or "U"
            avatar_url = getattr(self.user, "avatar_url", None)   # ← ajout

        can_delete = (
            current_user_id is not None
            and not self.is_ai
            and self.user_id == current_user_id
        )

        return {
            "id": self.id,
            "script_id": self.script_id,
            "user_id": self.user_id,
            "author": author_name,
            "avatar": avatar_initials,
            "avatar_url": avatar_url,           # ← ajout
            "text": self.text,
            "is_ai": self.is_ai,
            "parent_id": self.parent_id,
            "likes": self.likes,
            "scene_regenerated": self.scene_regenerated,
            "scene_index": self.scene_index,
            "can_delete": can_delete,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }