# backend/app/api/v1/routes/books.py

from fastapi import APIRouter, Depends, HTTPException, status, Query, File, UploadFile, Form
from sqlalchemy.orm import Session
from typing import Optional, List
import uuid
from pathlib import Path
from ....core.database import get_db
from ....core.paths import PDFS_DIR, COVERS_DIR
from ....core.dependencies import get_current_active_user, get_current_active_user_optional
from ....models.user import User
from ....models.book import Book
from ....models.book_comment import BookComment
from ....repositories.book_repository import BookRepository
from ..schemas.book_schemas import (
    BookCreate,
    BookUpdate,
    BookResponse,
    BookListResponse,
    BookCommentCreate,
    BookCommentUpdate,
    BookCommentResponse,
    CommentLikeResponse
)


router = APIRouter(prefix="/books", tags=["Bibliothèque"])

def _require_book_access(db: Session, book_id: int, current_user: Optional[User]) -> Book:
    book = db.query(Book).filter(Book.id == book_id).first()
    if book is None or (not book.is_public and (current_user is None or current_user.id != book.user_id)):
        raise HTTPException(status_code=404, detail="Livre non trouvé")
    return book

# ============================================================
#  UPLOAD DE FICHIERS
# ============================================================

@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    type: str = Form(...),
    current_user: User = Depends(get_current_active_user),
):
    """Upload sécurisé d’un PDF ou d’une image de couverture."""
    if type == "cover":
        type = "image"
    if type not in {"pdf", "image"}:
        raise HTTPException(status_code=400, detail="Type de fichier invalide.")

    max_size = 20 * 1024 * 1024 if type == "pdf" else 5 * 1024 * 1024
    data = await file.read(max_size + 1)
    await file.close()
    if not data:
        raise HTTPException(status_code=400, detail="Fichier vide.")
    if len(data) > max_size:
        raise HTTPException(status_code=413, detail="Fichier trop volumineux.")

    if type == "pdf":
        valid = data.startswith(b"%PDF-")
        extension = ".pdf"
    else:
        valid = (data.startswith(bytes([255, 216, 255])) or
                 data.startswith(bytes([137, 80, 78, 71, 13, 10, 26, 10])) or
                 (data.startswith(b"RIFF") and data[8:12] == b"WEBP"))
        extension = (".jpg" if data.startswith(bytes([255, 216, 255])) else
                     ".png" if data.startswith(bytes([137, 80, 78, 71])) else ".webp")
    if not valid:
        raise HTTPException(status_code=400, detail="Le contenu du fichier ne correspond pas au format autorisé.")

    storage_dir = PDFS_DIR if type == "pdf" else COVERS_DIR
    storage_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}{extension}"
    filepath = storage_dir / filename
    try:
        with filepath.open("xb") as destination:
            destination.write(data)
    except OSError:
        raise HTTPException(
            status_code=500,
            detail="Impossible d'enregistrer le fichier.",
        )
    folder = "pdfs" if type == "pdf" else "covers"
    return {"url": f"/uploads/{folder}/{filename}"}

# ============================================================
#  LIVRES - ROUTES PUBLIQUES
# ============================================================

@router.get("", response_model=BookListResponse)
def get_books(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    level: Optional[str] = None,
    subject_id: Optional[int] = None,
    search: Optional[str] = None,
    user_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """Récupère la liste des livres avec filtres"""
    repo = BookRepository(db)
    result = repo.get_books(
        skip=skip,
        limit=limit,
        level=level,
        subject_id=subject_id,
        search=search,
        user_id=user_id,
    )
    return result

@router.get("/{book_id}", response_model=BookResponse)
def get_book(
    book_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_active_user_optional),
):
    """Récupère un livre par son ID"""
    _require_book_access(db, book_id, current_user)
    repo = BookRepository(db)
    book = repo.get_book_by_id(book_id)
    if not book:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Livre non trouvé"
        )
    return book

# ============================================================
#  LIVRES - ROUTES PROTÉGÉES (nécessitent authentification)
# ============================================================

@router.post("", response_model=BookResponse, status_code=status.HTTP_201_CREATED)
def create_book(
    book: BookCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),  # ✅ Requis
):
    """Crée un nouveau livre (nécessite authentification)"""
    repo = BookRepository(db)
    return repo.create_book(current_user.id, book.model_dump())

@router.put("/{book_id}", response_model=BookResponse)
def update_book(
    book_id: int,
    book: BookUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),  # ✅ Requis
):
    """Met à jour un livre (nécessite authentification)"""
    repo = BookRepository(db)
    updated_book = repo.update_book(book_id, current_user.id, book.model_dump(exclude_unset=True))
    if not updated_book:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Livre non trouvé ou vous n'êtes pas l'auteur"
        )
    return updated_book

@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_book(
    book_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),  # ✅ Requis
):
    """Supprime un livre (nécessite authentification)"""
    repo = BookRepository(db)
    if not repo.delete_book(book_id, current_user.id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Livre non trouvé ou vous n'êtes pas l'auteur"
        )

@router.post("/{book_id}/like", response_model=bool)
def toggle_like(
    book_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Ajoute ou retire un like (nécessite authentification)"""
    _require_book_access(db, book_id, current_user)
    repo = BookRepository(db)
    return repo.toggle_like(book_id, current_user.id)

@router.get("/{book_id}/like", response_model=bool)
def get_user_like(
    book_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Vérifie si l'utilisateur a liké le livre (nécessite authentification)"""
    _require_book_access(db, book_id, current_user)
    repo = BookRepository(db)
    return repo.get_user_like(book_id, current_user.id)

# ============================================================
#  COMMENTAIRES
# ============================================================

@router.get("/{book_id}/comments", response_model=List[BookCommentResponse])
def get_comments(
    book_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_active_user_optional),
):
    """Récupère les commentaires d'un livre (public)"""
    _require_book_access(db, book_id, current_user)
    repo = BookRepository(db)
    comments = repo.get_comments_for_book(book_id)
    return comments

# backend/app/api/v1/routes/books.py

@router.post("/{book_id}/comments", response_model=BookCommentResponse, status_code=status.HTTP_201_CREATED)
def create_comment(
    book_id: int,
    comment: BookCommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Ajoute un commentaire à un livre"""
    _require_book_access(db, book_id, current_user)
    repo = BookRepository(db)

    try:
        result = repo.create_comment(
            book_id=book_id,
            user_id=current_user.id,
            content=comment.content,
            parent_id=comment.parent_id,  
        )
        return result
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
@router.put("/comments/{comment_id}", response_model=BookCommentResponse)
def update_comment(
    comment_id: int,
    comment: BookCommentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),  # ✅ Requis
):
    """Met à jour un commentaire (nécessite authentification)"""
    repo = BookRepository(db)
    updated = repo.update_comment(comment_id, current_user.id, comment.content)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Commentaire non trouvé ou vous n'êtes pas l'auteur"
        )
    return updated

@router.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(
    comment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),  # ✅ Requis
):
    """Supprime un commentaire (nécessite authentification)"""
    repo = BookRepository(db)
    if not repo.delete_comment(comment_id, current_user.id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Commentaire non trouvé ou vous n'êtes pas l'auteur"
        )
        
        
@router.post("/comments/{comment_id}/like", response_model=bool)
def toggle_comment_like(
    comment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Ajoute ou retire un like sur un commentaire"""
    comment = db.query(BookComment).filter(BookComment.id == comment_id).first()
    if comment is None:
        raise HTTPException(status_code=404, detail="Commentaire non trouvé")
    _require_book_access(db, comment.book_id, current_user)
    repo = BookRepository(db)
    return repo.toggle_comment_like(comment_id, current_user.id)


