from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Callable, Iterable

from .errors import ToolError
from .filesystem import ProjectFilesystem
from .terminal import CommandRunner
from .testing import run_tests

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict  # JSON Schema de los argumentos
    func: Callable[..., Any]


@dataclass
class ToolOutput:
    content: str
    is_error: bool = False


def _format(result: Any) -> str:
    """Convierte lo que devuelve una herramienta en texto para el LLM."""
    if isinstance(result, str):
        return result
    if isinstance(result, list):
        return "\n".join(str(item) for item in result) or "(sin resultados)"
    if hasattr(result, "to_text"):
        return result.to_text()
    return str(result)


class ToolRegistry:
    """Conjunto de herramientas disponibles para un agente."""

    def __init__(self, tools: Iterable[Tool] = ()):
        self._tools: dict[str, Tool] = {}
        for tool in tools:
            self.register(tool)

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Herramienta duplicada: {tool.name}")
        self._tools[tool.name] = tool

    def names(self) -> list[str]:
        return list(self._tools)

    def tools(self) -> list[Tool]:
        return list(self._tools.values())

    def subset(self, names: Iterable[str]) -> ToolRegistry:
        """Registro con solo algunas herramientas (cada agente recibe solo las que necesita)."""
        return ToolRegistry(
            self._tools[name] for name in names
        )  # KeyError si no existe

    def execute(self, name: str, arguments: dict | None) -> ToolOutput:
        """Ejecuta una herramienta. Nunca levanta excepciones: los errores vuelven como texto."""
        tool = self._tools.get(name)
        if tool is None:
            available = ", ".join(self._tools) or "ninguna"
            return ToolOutput(
                f"Herramienta desconocida: {name}. Disponibles: {available}", True
            )
        try:
            return ToolOutput(_format(tool.func(**(arguments or {}))))
        except ToolError as e:
            return ToolOutput(f"Error: {e}", True)
        except TypeError as e:
            return ToolOutput(f"Argumentos inválidos para {name}: {e}", True)
        except (
            Exception
        ) as e:  # red de seguridad: un bug en una herramienta no debe tirar al agente
            logger.exception("Error inesperado en la herramienta %s", name)
            return ToolOutput(f"Error inesperado en {name}: {e}", True)


def _schema(properties: dict, required: tuple[str, ...] = ()) -> dict:
    return {"type": "object", "properties": properties, "required": list(required)}


def filesystem_tools(fs: ProjectFilesystem) -> list[Tool]:
    return [
        Tool(
            "list_files",
            "Lista los archivos del proyecto. Usala primero para conocer la estructura.",
            _schema(
                {
                    "directory": {
                        "type": "string",
                        "description": "Carpeta a listar, relativa a la raíz. Por defecto '.'",
                    },
                    "recursive": {
                        "type": "boolean",
                        "description": "Si es false, lista solo un nivel. Por defecto true",
                    },
                }
            ),
            fs.list_files,
        ),
        Tool(
            "read_file",
            "Lee el contenido de un archivo de texto.",
            _schema(
                {"path": {"type": "string", "description": "Ruta relativa a la raíz"}},
                ("path",),
            ),
            fs.read_file,
        ),
        Tool(
            "write_file",
            "Crea o sobrescribe un archivo con el contenido completo indicado.",
            _schema(
                {
                    "path": {
                        "type": "string",
                        "description": "Ruta relativa a la raíz",
                    },
                    "content": {
                        "type": "string",
                        "description": "Contenido completo del archivo",
                    },
                },
                ("path", "content"),
            ),
            fs.write_file,
        ),
        Tool(
            "delete_file",
            "Elimina un archivo (no directorios).",
            _schema(
                {"path": {"type": "string", "description": "Ruta relativa a la raíz"}},
                ("path",),
            ),
            fs.delete_file,
        ),
        Tool(
            "search_code",
            "Busca una expresión regular en los archivos del proyecto. Devuelve 'ruta:línea: texto'.",
            _schema(
                {
                    "pattern": {
                        "type": "string",
                        "description": "Expresión regular a buscar",
                    },
                    "glob": {
                        "type": "string",
                        "description": "Filtro de archivos, por ejemplo '*.py'. Por defecto '*'",
                    },
                },
                ("pattern",),
            ),
            fs.search_code,
        ),
    ]


def command_tools(runner: CommandRunner) -> list[Tool]:
    def _run_tests(command: str | None = None):
        return run_tests(runner, command) if command else run_tests(runner)

    return [
        Tool(
            "run_command",
            "Ejecuta un comando en la raíz del proyecto (sin shell: no hay pipes ni &&). "
            "Los comandos destructivos requieren aprobación del usuario.",
            _schema(
                {"command": {"type": "string", "description": "Comando a ejecutar"}},
                ("command",),
            ),
            runner.run_command,
        ),
        Tool(
            "run_tests",
            "Ejecuta la suite de tests y devuelve un informe con exitosos, fallidos y estado.",
            _schema(
                {
                    "command": {
                        "type": "string",
                        "description": "Comando de tests. Por defecto pytest",
                    }
                }
            ),
            _run_tests,
        ),
    ]


def default_registry(fs: ProjectFilesystem, runner: CommandRunner) -> ToolRegistry:
    return ToolRegistry([*filesystem_tools(fs), *command_tools(runner)])
