from __future__ import annotations

import re
from pathlib import Path

from .errors import PathOutsideRootError, ToolError

IGNORED_DIRS = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    ".pytest_cache",
    ".idea",
    ".vscode",
}
MAX_READ_CHARS = 100_000


class ProjectFilesystem:
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()
        if not self.root.is_dir():
            raise ToolError(f"La raíz del proyecto no existe: {self.root}")

    # ---------- helpers internos ----------

    def _resolve(self, path: str) -> Path:
        resolved = (self.root / path).resolve()
        if not resolved.is_relative_to(self.root):
            raise PathOutsideRootError(f"Ruta fuera del proyecto: {path}")
        return resolved

    def _is_ignored(self, path: Path) -> bool:
        return any(part in IGNORED_DIRS for part in path.relative_to(self.root).parts)

    def _rel(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()

    # ---------- herramientas ----------

    def list_files(self, directory: str = ".", recursive: bool = True) -> list[str]:
        """Lista archivos bajo `directory`. En modo no recursivo, las carpetas terminan en '/'."""
        base = self._resolve(directory)
        if not base.is_dir():
            raise ToolError(f"No es un directorio: {directory}")

        entries = base.rglob("*") if recursive else base.iterdir()
        result = []
        for p in entries:
            if self._is_ignored(p):
                continue
            if p.is_file():
                result.append(self._rel(p))
            elif p.is_dir() and not recursive:
                result.append(self._rel(p) + "/")
        return sorted(result)

    def read_file(self, path: str, max_chars: int = MAX_READ_CHARS) -> str:
        """Devuelve el contenido de un archivo de texto (truncado si es muy largo)."""
        target = self._resolve(path)
        if not target.is_file():
            raise ToolError(f"El archivo no existe: {path}")
        try:
            content = target.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise ToolError(f"No es un archivo de texto UTF-8: {path}")
        if len(content) > max_chars:
            return (
                content[:max_chars]
                + f"\n... [truncado: {len(content)} caracteres en total]"
            )
        return content

    def write_file(self, path: str, content: str) -> str:
        """Crea o sobrescribe un archivo (creando carpetas intermedias si hace falta)."""
        target = self._resolve(path)
        if self._is_ignored(target):
            raise ToolError(f"No se permite escribir en una carpeta ignorada: {path}")
        if target.is_dir():
            raise ToolError(f"La ruta es un directorio: {path}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"Archivo escrito: {self._rel(target)}"

    def delete_file(self, path: str) -> str:
        """Elimina un único archivo. No elimina directorios."""
        target = self._resolve(path)
        if self._is_ignored(target):
            raise ToolError(f"No se permite borrar en una carpeta ignorada: {path}")
        if not target.is_file():
            raise ToolError(f"El archivo no existe o no es un archivo: {path}")
        target.unlink()
        return f"Archivo eliminado: {self._rel(target)}"

    def search_code(
        self, pattern: str, glob: str = "*", max_results: int = 50
    ) -> list[str]:
        """Busca una regex línea por línea. Devuelve 'ruta:línea: texto'."""
        try:
            regex = re.compile(pattern)
        except re.error as e:
            raise ToolError(f"Expresión regular inválida: {e}")

        results: list[str] = []
        for p in sorted(self.root.rglob(glob)):
            if not p.is_file() or self._is_ignored(p):
                continue
            try:
                lines = p.read_text(encoding="utf-8").splitlines()
            except UnicodeDecodeError:
                continue  # archivo binario
            for number, line in enumerate(lines, start=1):
                if regex.search(line):
                    results.append(f"{self._rel(p)}:{number}: {line.strip()}")
                    if len(results) >= max_results:
                        return results
        return results
