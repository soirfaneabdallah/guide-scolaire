import logging
from typing import Optional
from fastapi import Depends, HTTPException, status, Request, Query
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from ..core.security import decode_token
from ..core.database import get_db
from ..models.user import User

logger = logging.getLogger(__name__)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

def _user_from_token(token: Optional[str], db: Session) -> Optional[User]:
    if not token:
        return None
    payload = decode_token(token, expected_type="access")
    subject = payload.get("sub")
    if not subject:
        return None
    try:
        user_id = int(subject)
    except (TypeError, ValueError):
        return None
    user = db.query(User).filter(User.id == user_id).first()
    if user is None or not user.is_active:
        return None
    return user

async def get_current_user(token: Optional[str] = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    user = _user_from_token(token, db)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Identifiants invalides", headers={"WWW-Authenticate": "Bearer"})
    return user

async def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    return current_user

async def get_current_active_user_optional(token: Optional[str] = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Optional[User]:
    return _user_from_token(token, db)

async def get_current_user_from_query_or_header(
    request: Request,
    token: Optional[str] = Query(None, description="Jeton média temporaire, limité à une vidéo"),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate media requests with a scoped token, never a full access JWT in a URL."""
    authorization = request.headers.get("authorization", "")
    header_token = (
        authorization[7:].strip()
        if authorization.lower().startswith("bearer ")
        else None
    )
    if header_token:
        user = _user_from_token(header_token, db)
        if user is not None:
            return user
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Jeton d'accès invalide.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    script_id = request.path_params.get("script_id")
    book_id = request.path_params.get("book_id")
    media_id = (
        f"book:{book_id}"
        if book_id is not None
        else str(script_id) if script_id is not None else None
    )
    payload = decode_token(token, expected_type="media") if token else {}
    if (
        not payload
        or not media_id
        or str(payload.get("media_id")) != media_id
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Jeton média invalide ou expiré.",
        )

    try:
        user_id = int(payload.get("sub"))
    except (TypeError, ValueError):
        user_id = None
    user = (
        db.query(User).filter(User.id == user_id).first()
        if user_id is not None
        else None
    )
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Compte utilisateur inactif ou introuvable.",
        )
    return user
