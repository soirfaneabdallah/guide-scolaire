# backend/app/api/v1/routes/auth.py

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
import os
import shutil
from datetime import datetime
from typing import Optional
from ....core.database import get_db
from ....core.dependencies import get_current_active_user
from ....services.auth_service import AuthService
from ....models.user import User
from ..schemas.auth_schemas import (
    LoginRequest,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
    RefreshTokenRequest,
    UserResponse,
    UserUpdateRequest,
    PasswordChangeRequest,
)

from ....models.password_reset_token import PasswordResetToken
from ....services.email_service import EmailService
from pydantic import BaseModel, EmailStr, Field
from datetime import datetime
import re
import hashlib
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


router = APIRouter(prefix="/auth", tags=["Authentification"])

# ============================================================
#  AUTHENTIFICATION
# ============================================================

@router.post("/login", response_model=TokenResponse)
def login(
    request: LoginRequest,
    db: Session = Depends(get_db),
):
    """Authentification utilisateur"""
    auth_service = AuthService(db)
    logger.info("Login attempt")
    try:
        result = auth_service.login(request.email, request.password)
        return result
    except ValueError as e:
        logger.warning("Login rejected")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect"
        )

@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
def register(
    request: RegisterRequest,
    db: Session = Depends(get_db),
):
    """Inscription d'un nouvel utilisateur"""
    auth_service = AuthService(db)
    
    try:
        user = auth_service.register(
            email=request.email,
            password=request.password,
            first_name=request.first_name,
            last_name=request.last_name,
            level=request.level,
            school=request.school,
            phone_number=request.phone_number,
            role=request.role,
        )
        return user
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

@router.post("/refresh", response_model=TokenResponse)
def refresh_token(
    request: RefreshTokenRequest,
    db: Session = Depends(get_db),
):
    """Rafraîchit le token d'accès"""
    auth_service = AuthService(db)
    
    try:
        result = auth_service.refresh_token(request.refresh_token)
        return result
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )

# ============================================================
#  PROFIL UTILISATEUR
# ============================================================

@router.get("/me", response_model=UserResponse)
def get_current_user_info(
    current_user: User = Depends(get_current_active_user),
):
    """Récupère les informations de l'utilisateur connecté"""
    return current_user

@router.put("/me", response_model=UserResponse)
def update_current_user(
    request: UserUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Met à jour le profil de l'utilisateur connecté"""
    auth_service = AuthService(db)
    
    user = auth_service.update_user(
        current_user.id,
        **request.model_dump(exclude_unset=True)
    )
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    
    return user

# ============================================================
#  AVATAR (PHOTO DE PROFIL)
# ============================================================

@router.post("/me/avatar")
async def update_avatar(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Enregistre un avatar après contrôle de taille et de signature binaire."""
    import uuid

    data = await file.read(5 * 1024 * 1024 + 1)
    await file.close()
    if not data:
        raise HTTPException(status_code=400, detail="Fichier vide.")
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="L'image ne doit pas dépasser 5 Mo.")

    if data.startswith(bytes([255, 216, 255])):
        extension = ".jpg"
    elif data.startswith(bytes([137, 80, 78, 71, 13, 10, 26, 10])):
        extension = ".png"
    elif data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        extension = ".webp"
    else:
        raise HTTPException(status_code=400, detail="Format d'image non autorisé.")

    avatar_dir = os.path.realpath(os.path.join("uploads", "avatars"))
    os.makedirs(avatar_dir, exist_ok=True)
    filename = uuid.uuid4().hex + extension
    filepath = os.path.join(avatar_dir, filename)
    try:
        with open(filepath, "xb") as destination:
            destination.write(data)
    except OSError:
        raise HTTPException(status_code=500, detail="Impossible d'enregistrer l'avatar.")

    old_url = current_user.avatar_url or ""
    current_user.avatar_url = "/uploads/avatars/" + filename
    try:
        db.commit()
        db.refresh(current_user)
    except Exception:
        db.rollback()
        try:
            os.remove(filepath)
        except OSError:
            pass
        raise HTTPException(status_code=500, detail="Impossible de mettre à jour le profil.")

    if old_url.startswith("/uploads/avatars/"):
        old_name = os.path.basename(old_url)
        old_path = os.path.realpath(os.path.join(avatar_dir, old_name))
        if os.path.dirname(old_path) == avatar_dir and old_path != filepath:
            try:
                os.remove(old_path)
            except OSError:
                pass

    return {"avatar_url": current_user.avatar_url, "message": "Photo de profil mise à jour avec succès"}


@router.delete("/me/avatar", status_code=status.HTTP_204_NO_CONTENT)
def delete_avatar(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Supprime uniquement un avatar situé dans le dossier prévu à cet effet."""
    avatar_url = current_user.avatar_url or ""
    if avatar_url.startswith("/uploads/avatars/"):
        avatar_dir = os.path.realpath(os.path.join("uploads", "avatars"))
        avatar_path = os.path.realpath(os.path.join(avatar_dir, os.path.basename(avatar_url)))
        if os.path.dirname(avatar_path) == avatar_dir:
            try:
                os.remove(avatar_path)
            except FileNotFoundError:
                pass
            except OSError:
                logger.warning("Unable to remove avatar file")
    current_user.avatar_url = None
    db.commit()
    return None

# ============================================================
#  CHANGEMENT DE MOT DE PASSE
# ============================================================

@router.put("/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    request: PasswordChangeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Change le mot de passe avec un corps JSON, jamais dans l'URL."""
    from ....core.security import verify_password, get_password_hash
    if not verify_password(request.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Mot de passe actuel incorrect")
    current_user.password_hash = get_password_hash(request.new_password)
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == current_user.id,
        PasswordResetToken.used.is_(False),
    ).update({"used": True, "used_at": datetime.utcnow()}, synchronize_session=False)
    db.commit()
    return None

class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=32, max_length=256)
    new_password: str = Field(..., min_length=8, max_length=72)


# ============================================================
# ROUTE : DEMANDE DE RÉINITIALISATION
# ============================================================

@router.post("/forgot-password")
async def forgot_password(
    request: ForgotPasswordRequest,
    db: Session = Depends(get_db),
):
    """
    Envoie un email de réinitialisation de mot de passe.

    ⚠️ Pour des raisons de sécurité, on renvoie TOUJOURS un succès
    (même si l'email n'existe pas) pour éviter l'énumération de comptes.
    """
    logger.info("Password reset requested")

    # 1. Chercher l'utilisateur
    user = db.query(User).filter(User.email == request.email.lower()).first()

    if not user:
        logger.info("Password reset request did not match an account")
        # ⚠️ On renvoie quand même un succès
        return {
            "message": "Si un compte existe avec cet email, un lien de "
                       "réinitialisation a été envoyé.",
            "sent": True,
        }

    # 2. Invalider les anciens tokens non utilisés
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.used == False,
    ).update({"used": True, "used_at": datetime.utcnow()})

    # 3. Créer un nouveau token
    raw_token = PasswordResetToken.generate_token()
    token = PasswordResetToken(
        user_id=user.id,
        token=hashlib.sha256(raw_token.encode("utf-8")).hexdigest(),
        expires_at=PasswordResetToken.default_expiry(),
    )
    db.add(token)
    db.commit()
    db.refresh(token)

    # 4. Envoyer l'email
    email_service = EmailService()
    user_name = user.first_name or user.email.split("@")[0]
    email_service.send_password_reset_email(
        to_email=user.email,
        user_name=user_name,
        reset_token=raw_token,
    )

    logger.info("Password reset email processing completed")

    return {
        "message": "Si un compte existe avec cet email, un lien de "
                   "réinitialisation a été envoyé.",
        "sent": True,
    }


# ============================================================
# ROUTE : VÉRIFIER UN TOKEN
# ============================================================

@router.get("/verify-reset-token/{token}")
async def verify_reset_token(token: str, db: Session = Depends(get_db)):
    """Vérifie si un token de réinitialisation est valide."""
    token_digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    reset_token = db.query(PasswordResetToken).filter(
        PasswordResetToken.token == token_digest,
    ).first()

    if not reset_token:
        raise HTTPException(404, detail="Token invalide")

    if not reset_token.is_valid:
        if reset_token.used:
            raise HTTPException(400, detail="Ce lien a déjà été utilisé")
        if reset_token.is_expired:
            raise HTTPException(400, detail="Ce lien a expiré")

    # Récupérer l'email masqué pour affichage
    user = db.query(User).filter(User.id == reset_token.user_id).first()
    masked_email = _mask_email(user.email) if user else None

    return {
        "valid": True,
        "email": masked_email,
    }


# ============================================================
# ROUTE : RÉINITIALISER LE MOT DE PASSE
# ============================================================

@router.post("/reset-password")
async def reset_password(
    request: ResetPasswordRequest,
    db: Session = Depends(get_db),
):
    """Réinitialise le mot de passe avec un token valide."""
    logger.info("Password reset submitted")

    # 1. Vérifier le token
    token_digest = hashlib.sha256(request.token.encode("utf-8")).hexdigest()
    reset_token = db.query(PasswordResetToken).filter(
        PasswordResetToken.token == token_digest,
    ).first()

    if not reset_token:
        raise HTTPException(404, detail="Token invalide")

    if not reset_token.is_valid:
        if reset_token.used:
            raise HTTPException(400, detail="Ce lien a déjà été utilisé")
        raise HTTPException(400, detail="Ce lien a expiré")

    # 2. Récupérer l'utilisateur
    user = db.query(User).filter(User.id == reset_token.user_id).first()
    if not user:
        raise HTTPException(404, detail="Utilisateur introuvable")

    # 3. Valider le nouveau mot de passe
    from ....core.security import get_password_hash

    # 4. Mettre à jour le mot de passe
    user.password_hash = get_password_hash(request.new_password)
    db.add(user)

    # 5. Marquer le token comme utilisé
    changed = db.query(PasswordResetToken).filter(
        PasswordResetToken.id == reset_token.id,
        PasswordResetToken.used.is_(False),
        PasswordResetToken.expires_at > datetime.utcnow(),
    ).update({"used": True, "used_at": datetime.utcnow()}, synchronize_session=False)
    if changed != 1:
        db.rollback()
        raise HTTPException(status_code=400, detail="Ce lien est invalide ou a expiré.")
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.id != reset_token.id,
        PasswordResetToken.used.is_(False),
    ).update({"used": True, "used_at": datetime.utcnow()}, synchronize_session=False)
    db.commit()

    logger.info("Password reset completed")

    return {
        "message": "Ton mot de passe a été réinitialisé. "
                   "Tu peux maintenant te connecter.",
        "success": True,
    }


# ============================================================
# HELPER : masquer un email
# ============================================================

def _mask_email(email: str) -> str:
    """Masque un email : ab***@gmail.com"""
    if "@" not in email:
        return email
    local, domain = email.split("@", 1)
    if len(local) <= 2:
        masked = local[0] + "*"
    else:
        masked = local[0] + "***" + local[-1]
    return f"{masked}@{domain}"