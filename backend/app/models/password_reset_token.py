# backend/app/models/password_reset_token.py

from sqlalchemy import Column, String, Integer, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime, timedelta
import uuid
import secrets

from ..core.database import Base


class PasswordResetToken(Base):
    """Token de réinitialisation de mot de passe."""

    __tablename__ = "password_reset_tokens"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Le token est envoyé à l'utilisateur par email
    token = Column(String, unique=True, nullable=False, index=True)

    # Expire après 1 heure
    expires_at = Column(DateTime, nullable=False)

    # Utilisé (empêche la réutilisation)
    used = Column(Boolean, default=False, nullable=False)
    used_at = Column(DateTime, nullable=True)

    # Traçabilité
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    ip_address = Column(String, nullable=True)

    user = relationship("User", backref="password_reset_tokens")

    @staticmethod
    def generate_token() -> str:
        """Génère un token URL-safe de 32 octets."""
        return secrets.token_urlsafe(32)

    @staticmethod
    def default_expiry() -> datetime:
        """Expiration par défaut : 1 heure."""
        return datetime.utcnow() + timedelta(hours=1)

    @property
    def is_expired(self) -> bool:
        return datetime.utcnow() > self.expires_at

    @property
    def is_valid(self) -> bool:
        return not self.used and not self.is_expired