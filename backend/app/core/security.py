from datetime import datetime, timedelta
from typing import Optional
import jwt
from passlib.context import CryptContext
from .config import settings

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto", pbkdf2_sha256__default_rounds=310000)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except (ValueError, TypeError):
        return False

def get_password_hash(password: str) -> str:
    if not isinstance(password, str) or not password or len(password) > 72:
        raise ValueError("Le mot de passe doit contenir entre 1 et 72 caractères.")
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    now = datetime.utcnow()
    payload = data.copy()
    payload.update({"iat": int(now.timestamp()), "exp": int((now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))).timestamp()), "type": "access"})
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

def create_refresh_token(data: dict) -> str:
    now = datetime.utcnow()
    payload = data.copy()
    payload.update({"iat": int(now.timestamp()), "exp": int((now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)).timestamp()), "type": "refresh"})
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_media_token(
    user_id: int,
    media_id: str,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a short-lived token scoped to one media asset, not the user account."""
    now = datetime.utcnow()
    lifetime = expires_delta or timedelta(minutes=30)
    payload = {
        "sub": str(user_id),
        "media_id": str(media_id),
        "iat": int(now.timestamp()),
        "exp": int((now + lifetime).timestamp()),
        "type": "media",
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

def decode_token(token: str, expected_type: Optional[str] = None) -> dict:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM], options={"require": ["exp", "sub"]})
        if expected_type and payload.get("type") != expected_type:
            return {}
        return payload
    except (jwt.PyJWTError, TypeError, ValueError):
        return {}
