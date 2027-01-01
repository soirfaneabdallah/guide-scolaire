# ============================================================
# FICHIER: ia-service/src/api/routes/manim_render.py
# DESCRIPTION: Rendu Manim contrôlé et à concurrence limitée
# ============================================================

import ast
import asyncio
import hmac
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import Response
import httpx
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/manim", tags=["Manim"])

QUALITY_DIRS = {"l": "480p15", "m": "720p30", "h": "1080p60"}
MAX_CODE_CHARS = 48_000
MAX_OUTPUT_BYTES = 80 * 1024 * 1024
RENDER_TIMEOUT_SECONDS = 300
_RENDER_SEMAPHORE = asyncio.Semaphore(
    max(1, int(os.getenv("MANIM_MAX_CONCURRENT_RENDERS", "1")))
)

_ALLOWED_AST_NODES = {
    ast.Module, ast.ImportFrom, ast.alias,
    ast.ClassDef, ast.FunctionDef, ast.arguments, ast.arg,
    ast.Expr, ast.Assign, ast.AnnAssign, ast.AugAssign,
    ast.Name, ast.Load, ast.Store, ast.Attribute, ast.Call, ast.keyword,
    ast.Constant, ast.UnaryOp, ast.UAdd, ast.USub, ast.BinOp,
    ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod,
    ast.Compare, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
    ast.BoolOp, ast.And, ast.Or, ast.If, ast.IfExp, ast.For,
    ast.Pass, ast.Return, ast.List, ast.Tuple, ast.Dict,
    ast.Subscript, ast.Slice, ast.Starred,
}
_ALLOWED_IMPORTS = {"manim", "math"}
_FORBIDDEN_NAMES = {
    "open", "input", "eval", "exec", "compile", "__import__",
    "globals", "locals", "vars", "getattr", "setattr", "delattr",
    "breakpoint", "help", "memoryview",
}
_SCENE_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,79}$")


class ManimRenderRequest(BaseModel):
    code: str = Field(min_length=10, max_length=MAX_CODE_CHARS)
    scene_name: str = Field(min_length=1, max_length=80)
    quality: str = "l"


class _ManimCodeValidator(ast.NodeVisitor):
    """Reject Python constructs and imports not needed for declarative Manim scenes."""

    def __init__(self, scene_name: str):
        self.scene_name = scene_name
        self.scene_classes: set[str] = set()

    def generic_visit(self, node: ast.AST) -> None:
        if type(node) not in _ALLOWED_AST_NODES:
            raise ValueError(
                f"Construction Python interdite : {type(node).__name__}"
            )
        super().generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.level != 0 or node.module not in _ALLOWED_IMPORTS:
            raise ValueError("Seuls les imports explicites depuis manim et math sont autorisés.")
        if not node.names:
            raise ValueError("Import vide.")
        for alias in node.names:
            name = alias.name
            if name != "*" and (
                name.startswith("_") or name in _FORBIDDEN_NAMES
            ):
                raise ValueError("Symbole d'import non autorisé.")
        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        if node.decorator_list or node.keywords:
            raise ValueError("Décorateurs et métaclasses interdits.")
        allowed_bases = {
            "Scene", "MovingCameraScene", "ThreeDScene", "ZoomedScene",
            "VectorScene",
        }
        base_names = {
            base.id for base in node.bases if isinstance(base, ast.Name)
        }
        if not (base_names & allowed_bases):
            raise ValueError("La classe doit hériter d'une scène Manim autorisée.")
        self.scene_classes.add(node.name)
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        if node.decorator_list or node.name.startswith("_"):
            raise ValueError("Fonction privée ou décorateur non autorisé.")
        if node.name != "construct":
            raise ValueError("Une scène Manim ne doit définir que construct().")
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        if node.id.startswith("__") or node.id in _FORBIDDEN_NAMES:
            raise ValueError(f"Nom Python interdit : {node.id}")
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr.startswith("_") or "__" in node.attr:
            raise ValueError("Accès aux attributs privés interdit.")
        self.generic_visit(node)


def validate_manim_code(code: str, scene_name: str) -> None:
    """Validate bounded, ordinary Manim scene syntax before subprocess execution."""
    if not _SCENE_IDENTIFIER.fullmatch(scene_name):
        raise ValueError("Nom de scène Manim invalide.")
    if len(code) > MAX_CODE_CHARS:
        raise ValueError("Le code Manim dépasse la taille maximale autorisée.")

    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        raise ValueError(
            f"Syntaxe Python invalide à la ligne {exc.lineno}: {exc.msg}"
        ) from exc

    validator = _ManimCodeValidator(scene_name)
    validator.visit(tree)
    if scene_name not in validator.scene_classes:
        raise ValueError(
            f"La classe de scène '{scene_name}' est absente du code fourni."
        )
    if len(validator.scene_classes) != 1:
        raise ValueError("Une seule classe de scène est autorisée.")
    if not any(
        isinstance(node, ast.ImportFrom) and node.module == "manim"
        for node in tree.body
    ):
        raise ValueError("Le code doit importer les éléments depuis Manim CE.")


def _renderer_environment(work_dir: Path) -> dict[str, str]:
    """Do not pass backend/IA API keys or the parent process environment to Manim."""
    allowed_keys = (
        "PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "HOME",
        "LANG", "LC_ALL",
    )
    env = {
        key: os.environ[key]
        for key in allowed_keys
        if os.environ.get(key)
    }
    home = work_dir / "home"
    cache = work_dir / "cache"
    home.mkdir(exist_ok=True)
    cache.mkdir(exist_ok=True)
    env.update({
        "HOME": str(home),
        "MPLCONFIGDIR": str(cache),
        "XDG_CACHE_HOME": str(cache),
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "QT_QPA_PLATFORM": "offscreen",
    })
    return env


def _run_manim(command: list[str], work_dir: Path) -> subprocess.CompletedProcess[str]:
    """Execute with a minimal environment and a fixed working directory."""
    return subprocess.run(
        command,
        cwd=str(work_dir),
        env=_renderer_environment(work_dir),
        capture_output=True,
        text=True,
        timeout=RENDER_TIMEOUT_SECONDS,
        check=False,
    )


@router.post("/render")
async def render_manim(
    request: ManimRenderRequest,
    x_ia_service_token: str | None = Header(default=None),
):
    """Render a model-generated scene after strict syntax/import validation.

    This is defense-in-depth, not an OS sandbox. Production deployments must
    run this service as a non-root process with no application secrets, a
    read-only filesystem except its temporary directory, and outbound network
    disabled at the container/network policy layer.
    """
    expected_token = os.environ.get("IA_SERVICE_INTERNAL_TOKEN", "").strip()
    if not expected_token:
        raise HTTPException(
            status_code=503,
            detail="Service Manim indisponible : jeton interne non configuré.",
        )
    if not x_ia_service_token or not hmac.compare_digest(
        x_ia_service_token,
        expected_token,
    ):
        raise HTTPException(status_code=401, detail="Authentification interne requise.")

    if request.quality not in QUALITY_DIRS:
        raise HTTPException(status_code=400, detail="Qualité Manim invalide.")

    try:
        validate_manim_code(request.code, request.scene_name)
    except ValueError as exc:
        logger.warning(
            "Code Manim refusé (scène=%s): %s",
            request.scene_name,
            exc,
        )
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    render_mode = os.getenv("MANIM_RENDER_MODE", "local").strip().lower()
    environment = os.getenv("ENVIRONMENT", "development").strip().lower()

    if environment == "production" and render_mode != "remote":
        raise HTTPException(
            status_code=503,
            detail=(
                "Le rendu local n'est pas autorisé en production. "
                "Configurez le service Manim isolé."
            ),
        )

    if render_mode == "remote":
        renderer_url = os.getenv("MANIM_RENDERER_URL", "").strip().rstrip("/")
        renderer_hostport = os.getenv("MANIM_RENDERER_HOSTPORT", "").strip()
        if not renderer_url and renderer_hostport:
            renderer_url = f"http://{renderer_hostport}"
        renderer_token = os.getenv("MANIM_RENDERER_TOKEN", "").strip()
        if not renderer_url or not renderer_token:
            raise HTTPException(
                status_code=503,
                detail="Le service Manim isolé n'est pas entièrement configuré.",
            )
        try:
            timeout = httpx.Timeout(360.0, connect=10.0, pool=10.0)
            async with httpx.AsyncClient(timeout=timeout) as client:
                remote_response = await client.post(
                    f"{renderer_url}/render",
                    json=request.model_dump(),
                    headers={"X-Manim-Render-Token": renderer_token},
                )
                remote_response.raise_for_status()
            media_type = remote_response.headers.get("content-type", "")
            if not media_type.lower().startswith("video/mp4"):
                raise HTTPException(
                    status_code=502,
                    detail="Le moteur Manim distant n'a pas retourné de MP4.",
                )
            if not remote_response.content or len(remote_response.content) > MAX_OUTPUT_BYTES:
                raise HTTPException(
                    status_code=502,
                    detail="Le fichier retourné par le moteur Manim est invalide.",
                )
            return Response(
                content=remote_response.content,
                media_type="video/mp4",
                headers={
                    "Content-Disposition": 'inline; filename="scene.mp4"',
                    "Cache-Control": "no-store",
                    "Content-Length": str(len(remote_response.content)),
                },
            )
        except HTTPException:
            raise
        except httpx.TimeoutException as exc:
            raise HTTPException(
                status_code=504,
                detail="Le moteur Manim isolé n'a pas terminé dans le délai autorisé.",
            ) from exc
        except httpx.HTTPStatusError as exc:
            logger.error(
                "Renderer Manim distant HTTP %s: %s",
                exc.response.status_code,
                (exc.response.text or "")[:1200],
            )
            raise HTTPException(
                status_code=502,
                detail="Le moteur Manim isolé a refusé ou échoué le rendu.",
            ) from exc
        except httpx.HTTPError as exc:
            logger.exception("Connexion au moteur Manim isolé impossible.")
            raise HTTPException(
                status_code=503,
                detail="Le moteur Manim isolé est indisponible.",
            ) from exc

    if render_mode != "local":
        raise HTTPException(
            status_code=503,
            detail="MANIM_RENDER_MODE doit être 'local' ou 'remote'.",
        )

    async with _RENDER_SEMAPHORE:
        work_dir = Path(tempfile.gettempdir()) / f"manim_{uuid.uuid4().hex}"
        media_dir = work_dir / "media"
        work_dir.mkdir(parents=True, exist_ok=False)

        try:
            code_file = work_dir / "scene.py"
            code_file.write_text(request.code, encoding="utf-8")

            command = [
                sys.executable,
                "-m",
                "manim",
                f"-q{request.quality}",
                "--disable_caching",
                "--media_dir",
                str(media_dir),
                "-o",
                "output",
                str(code_file),
                request.scene_name,
            ]

            logger.info(
                "Rendu Manim : scène=%s, qualité=%s, chars=%s",
                request.scene_name,
                request.quality,
                len(request.code),
            )
            try:
                process = await asyncio.to_thread(
                    _run_manim,
                    command,
                    work_dir,
                )
            except subprocess.TimeoutExpired as exc:
                logger.error("Timeout Manim après %ss.", RENDER_TIMEOUT_SECONDS)
                raise HTTPException(
                    status_code=504,
                    detail="Le rendu de la scène a dépassé le délai autorisé.",
                ) from exc

            if process.returncode != 0:
                diagnostic = "\n".join(
                    part.strip()
                    for part in (process.stderr or "", process.stdout or "")
                    if part and part.strip()
                )[-5000:]
                logger.error(
                    "Échec Manim (code=%s, scène=%s):\n%s",
                    process.returncode,
                    request.scene_name,
                    diagnostic or "(aucun diagnostic)",
                )
                raise HTTPException(
                    status_code=500,
                    detail={
                        "message": "Le moteur Manim n'a pas pu rendre cette scène.",
                        "diagnostic": diagnostic[:2500],
                    },
                )

            candidates = list(
                (media_dir / "videos" / "scene" / QUALITY_DIRS[request.quality]).glob("*.mp4")
            )
            if not candidates:
                candidates = list(media_dir.rglob("*.mp4"))
            if not candidates:
                raise HTTPException(
                    status_code=500,
                    detail="Manim a terminé sans produire de fichier MP4.",
                )

            mp4_path = candidates[0]
            if not mp4_path.is_file() or mp4_path.stat().st_size <= 1024:
                raise HTTPException(
                    status_code=500,
                    detail="Le fichier MP4 généré est vide ou invalide.",
                )
            if mp4_path.stat().st_size > MAX_OUTPUT_BYTES:
                raise HTTPException(
                    status_code=413,
                    detail="Le MP4 produit dépasse la taille maximale autorisée.",
                )

            video_bytes = mp4_path.read_bytes()
            logger.info("Scène Manim terminée : %s octets.", len(video_bytes))
            return Response(
                content=video_bytes,
                media_type="video/mp4",
                headers={
                    "Content-Disposition": 'inline; filename="scene.mp4"',
                    "Cache-Control": "no-store",
                    "Content-Length": str(len(video_bytes)),
                },
            )
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("Erreur inattendue du moteur Manim.")
            raise HTTPException(
                status_code=500,
                detail="Une erreur du moteur d'animation est survenue.",
            ) from exc
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)
