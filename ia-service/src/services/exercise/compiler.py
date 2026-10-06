# ia-service/src/services/exercise/compiler.py

import subprocess
import logging
import tempfile
import shutil
from pathlib import Path

logger = logging.getLogger(__name__)


class LatexCompiler:
    """Compile du LaTeX en PDF avec pdflatex."""

    def __init__(self, timeout: int = 60):
        self.timeout = timeout

    def compile(self, latex_code: str, output_name: str = "exercises") -> bytes:
        if not shutil.which("pdflatex"):
            raise RuntimeError(
                "pdflatex n'est pas installé. Installe TeX Live ou MiKTeX."
            )

        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            tex_file = tmpdir / f"{output_name}.tex"
            tex_file.write_text(latex_code, encoding="utf-8")

            for i in range(2):
                result = subprocess.run(
                    [
                        "pdflatex",
                        "-interaction=nonstopmode",
                        "-halt-on-error",
                        "-output-directory", str(tmpdir),
                        str(tex_file),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=self.timeout,
                    cwd=tmpdir,
                )

                if result.returncode != 0:
                    logger.error(f"pdflatex erreur (pass {i+1}):\n{result.stdout[-2000:]}")
                    errors = self._extract_errors(result.stdout)
                    raise RuntimeError(f"Erreur LaTeX :\n{errors}")

            pdf_file = tmpdir / f"{output_name}.pdf"
            if not pdf_file.exists():
                raise RuntimeError("Le PDF n'a pas été généré")

            pdf_bytes = pdf_file.read_bytes()
            logger.info(f"PDF compilé ({len(pdf_bytes)} octets)")
            return pdf_bytes

    def _extract_errors(self, log: str) -> str:
        lines = log.split("\n")
        errors = []
        for i, line in enumerate(lines):
            if line.startswith("!") or "Error" in line:
                context = lines[max(0, i-1):i+3]
                errors.extend(context)
                errors.append("---")
        return "\n".join(errors[:20])