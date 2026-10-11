from __future__ import annotations

import re
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

from .errors import ApprovalRequiredError, ToolError

# (comando, motivo) -> True si el usuario aprueba ejecutarlo
ApprovalCallback = Callable[[str, str], bool]

SHELLS = {"sh", "bash", "zsh", "dash", "fish"}
HIGH_RISK_PROGRAMS = {"sudo", "su", "dd", "shutdown", "reboot"}
_SQL_DESTRUCTIVE = re.compile(
    r"\b(drop\s+(database|table|schema)|truncate\s+table)\b", re.IGNORECASE
)

DEFAULT_TIMEOUT = 60
DEFAULT_MAX_OUTPUT_CHARS = 20_000


def is_dangerous(argv: Sequence[str]) -> str | None:
    if not argv:
        return None
    program = Path(argv[0]).name
    args = list(argv[1:])

    if program in HIGH_RISK_PROGRAMS or program.startswith("mkfs"):
        return f"comando de alto riesgo: {program}"
    if program in SHELLS:
        return "ejecuta un shell, cuyo contenido no se puede analizar"
    if program == "rm":
        for a in args:
            if a in ("--recursive", "--force") or (
                a.startswith("-") and not a.startswith("--") and set(a[1:]) & set("rRf")
            ):
                return "borrado recursivo o forzado (rm -r / -f)"
    if program in ("chmod", "chown") and ("-R" in args or "--recursive" in args):
        return f"{program} recursivo"
    if program == "git":
        if "reset" in args and "--hard" in args:
            return "git reset --hard descarta cambios sin commitear"
        if "clean" in args:
            return "git clean borra archivos sin seguimiento"
        if "push" in args and any(a == "-f" or a.startswith("--force") for a in args):
            return "git push forzado"
        if "branch" in args and "-D" in args:
            return "git branch -D borra una rama sin verificar su merge"
    if _SQL_DESTRUCTIVE.search(" ".join(argv)):
        return "sentencia SQL destructiva (DROP / TRUNCATE)"
    return None


@dataclass
class CommandResult:
    command: str
    exit_code: int | None
    stdout: str
    stderr: str
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out

    def to_text(self) -> str:
        parts = [f"$ {self.command}"]
        if self.timed_out:
            parts.append("[El comando excedió el tiempo límite y fue cortado]")
        else:
            parts.append(f"[exit code: {self.exit_code}]")
        if self.stdout:
            parts.append(f"--- stdout ---\n{self.stdout}")
        if self.stderr:
            parts.append(f"--- stderr ---\n{self.stderr}")
        return "\n".join(parts)


def _to_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


class CommandRunner:

    def __init__(
        self,
        root: str | Path,
        approval_callback: ApprovalCallback | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        max_output_chars: int = DEFAULT_MAX_OUTPUT_CHARS,
    ):
        self.root = Path(root).resolve()
        if not self.root.is_dir():
            raise ToolError(f"La raíz del proyecto no existe: {self.root}")
        self.approval_callback = approval_callback
        self.timeout = timeout
        self.max_output_chars = max_output_chars

    def _truncate(self, text: str) -> str:
        if len(text) <= self.max_output_chars:
            return text
        return (
            f"[... salida truncada, {len(text)} caracteres en total ...]\n"
            + text[-self.max_output_chars :]
        )

    def run_command(self, command: str | Sequence[str]) -> CommandResult:
        try:
            argv = shlex.split(command) if isinstance(command, str) else list(command)
        except ValueError as e:
            raise ToolError(f"Comando mal formado: {e}")
        if not argv:
            raise ToolError("Comando vacío")
        display = shlex.join(argv)

        reason = is_dangerous(argv)
        if reason:
            approved = (
                self.approval_callback(display, reason)
                if self.approval_callback
                else False
            )
            if not approved:
                raise ApprovalRequiredError(
                    f"El comando requiere aprobación explícita del usuario ({reason}): {display}"
                )

        try:
            proc = subprocess.run(
                argv,
                cwd=self.root,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=self.timeout,
            )
        except subprocess.TimeoutExpired as e:
            return CommandResult(
                display,
                None,
                self._truncate(_to_text(e.stdout)),
                self._truncate(_to_text(e.stderr)),
                timed_out=True,
            )
        except FileNotFoundError:
            raise ToolError(f"Comando no encontrado: {argv[0]}")
        except PermissionError:
            raise ToolError(f"Sin permisos para ejecutar: {argv[0]}")

        return CommandResult(
            display,
            proc.returncode,
            self._truncate(proc.stdout),
            self._truncate(proc.stderr),
        )
