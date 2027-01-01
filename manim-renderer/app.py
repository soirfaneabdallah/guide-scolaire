"""Private Manim renderer service.

This process is deployed separately from the IA/tutor API. It has no access
to the LLM provider key or the application's database credentials.
"""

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

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("private_manim_renderer")

app = FastAPI(
    title="Private Manim Renderer",
    description="Private, isolated rendering process for generated school lesson scenes.",
    version="1.0.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

MAX_CODE_CHARS = 48_000
MAX_OUTPUT_BYTES = 80 * 1024 * 1024
TIMEOUT_SECONDS = 300
QUALITY_DIRS = {"l": "480p15", "m": "720p30", "h": "1080p60"}
SCENE_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,79}$")
RENDER_SEMAPHORE = asyncio.Semaphore(
    max(1, int(os.getenv("MANIM_MAX_CONCURRENT_RENDERS", "1")))
)
ALLOWED_IMPORTS = {"manim", "math"}
FORBIDDEN_NAMES = {
    "open", "input", "eval", "exec", "compile", "__import__",
    "globals", "locals", "vars", "getattr", "setattr", "delattr",
    "breakpoint", "help", "memoryview",
}
ALLOWED_NODES = {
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


class RenderRequest(BaseModel):
    code: str = Field(min_length=10, max_length=MAX_CODE_CHARS)
    scene_name: str = Field(min_length=1, max_length=80)
    quality: str = "l"


class CodeValidator(ast.NodeVisitor):
    def __init__(self):
        self.scene_classes: set[str] = set()

    def generic_visit(self, node: ast.AST) -> None:
        if type(node) not in ALLOWED_NODES:
            raise ValueError(
                f"Construction Python interdite: {type(node).__name__}"
            )
        super().generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.level != 0 or node.module not in ALLOWED_IMPORTS:
            raise ValueError("Seuls les imports depuis manim et math sont autorisés.")
        for alias in node.names:
            if alias.name != "*" and (
                alias.name.startswith("_") or alias.name in FORBIDDEN_NAMES
            ):
                raise ValueError("Symbole d'import interdit.")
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
        if node.decorator_list or node.name != "construct":
            raise ValueError("Seule la méthode construct() est autorisée.")
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        if node.id.startswith("__") or node.id in FORBIDDEN_NAMES:
            raise ValueError(f"Nom Python interdit: {node.id}")
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr.startswith("_") or "__" in node.attr:
            raise ValueError("Accès aux attributs privés interdit.")
        self.generic_visit(node)


def validate_code(code: str, scene_name: str) -> None:
    if not SCENE_IDENTIFIER.fullmatch(scene_name):
        raise ValueError("Nom de scène invalide.")
    if len(code) > MAX_CODE_CHARS:
        raise ValueError("Code trop volumineux.")
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        raise ValueError(f"Syntaxe invalide ligne {exc.lineno}: {exc.msg}") from exc

    validator = CodeValidator()
    validator.visit(tree)
    if scene_name not in validator.scene_classes:
        raise ValueError("La classe demandée est absente du code.")
    if len(validator.scene_classes) != 1:
        raise ValueError("Une seule classe de scène est autorisée.")
    if len(validator.scene_classes) != 1:
        raise ValueError("Une seule classe de scène est autorisée.")
    if not any(
        isinstance(node, ast.ImportFrom) and node.module == "manim"
        for node in tree.body
    ):
        raise ValueError("Le code doit importer Manim Community Edition.")


def _minimal_environment(work_dir: Path) -> dict[str, str]:
    allowed = ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "HOME", "LANG", "LC_ALL")
    env = {key: os.environ[key] for key in allowed if os.environ.get(key)}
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


def _run_manime(command: list[str], work_dir: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=str(work_dir),
        env=_minimal_environment(work_dir),
        capture_output=True,
        text=True,
        timeout=TIMEOUT_SECONDS,
        check=False,
    )


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/ready")
async def ready():
    token = os.getenv("MANIM_RENDERER_TOKEN", "").strip()
    if len(token) < 32:
        raise HTTPException(
            status_code=503,
            detail="Le jeton interne du moteur de rendu n'est pas correctement configuré.",
        )
    return {"status": "ready", "engine": "manim-community"}


@app.post("/render")
async def render(
    request: RenderRequest,
    x_manim_render_token: str | None = Header(default=None),
):
    expected_token = os.getenv("MANIM_RENDERER_TOKEN", "").strip()
    if len(expected_token) < 32:
        raise HTTPException(status_code=503, detail="Moteur de rendu non configuré.")
    if not x_manim_render_token or not hmac.compare_digest(
        x_manim_render_token,
        expected_token,
    ):
        raise HTTPException(status_code=401, detail="Authentification interne requise.")

    if request.quality not in QUALITY_DIRS:
        raise HTTPException(status_code=400, detail="Qualité invalide.")
    try:
        validate_code(request.code, request.scene_name)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    async with RENDER_SEMAPHORE:
        work_dir = Path(tempfile.gettempdir()) / f"manim-render-{uuid.uuid4().hex}"
        media_dir = work_dir / "media"
        work_dir.mkdir(parents=True, exist_ok=False)
        try:
            code_file = work_dir / "scene.py"
            code_file.write_text(request.code, encoding="utf-8")
            command = [
                sys.executable, "-m", "manim",
                f"-q{request.quality}",
                "--disable_caching",
                "--media_dir", str(media_dir),
                "-o", "output",
                str(code_file),
                request.scene_name,
            ]
            try:
                result = await asyncio.to_thread(_run_manime, command, work_dir)
            except subprocess.TimeoutExpired as exc:
                raise HTTPException(
                    status_code=504,
                    detail="Délai de rendu dépassé.",
                ) from exc

            if result.returncode != 0:
                diagnostic = "\n".join(
                    value.strip()
                    for value in (result.stderr or "", result.stdout or "")
                    if value and value.strip()
                )[-3000:]
                logger.error(
                    "Rendu Manim échoué (code=%s): %s",
                    result.returncode,
                    diagnostic,
                )
                raise HTTPException(
                    status_code=500,
                    detail={
                        "message": "Le moteur Manim n'a pas pu produire la scène.",
                        "diagnostic": diagnostic[:1500],
                    },
                )

            candidates = list(
                (media_dir / "videos" / "scene" / QUALITY_DIRS[request.quality]).glob("*.mp4")
            )
            if not candidates:
                candidates = list(media_dir.rglob("*.mp4"))
            if not candidates:
                raise HTTPException(status_code=500, detail="Aucun MP4 produit.")

            output = candidates[0]
            size = output.stat().st_size
            if size < 1024 or size > MAX_OUTPUT_BYTES:
                raise HTTPException(status_code=413, detail="Taille du MP4 généré invalide.")
            data = output.read_bytes()
            return Response(
                content=data,
                media_type="video/mp4",
                headers={
                    "Content-Disposition": 'inline; filename="scene.mp4"',
                    "Cache-Control": "no-store",
                    "Content-Length": str(len(data)),
                },
            )
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)
