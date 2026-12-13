from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Literal, Sequence


@dataclass
class ToolSpec:
    """Descripción de una herramienta tal como se la mostramos al LLM."""

    name: str
    description: str
    parameters: dict  # JSON Schema


@dataclass
class ToolCall:
    """Pedido del LLM de ejecutar una herramienta."""

    id: str
    name: str
    arguments: dict


@dataclass
class Message:
    """Mensaje de la conversación, independiente del proveedor de LLM."""

    role: Literal["user", "assistant", "tool"]
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)  # solo role="assistant"
    tool_call_id: str | None = None  # solo role="tool"
    tool_name: str | None = None  # solo role="tool"
    is_error: bool = False  # solo role="tool"


@dataclass
class LLMResponse:
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)


class LLMError(Exception):
    """Falla al comunicarse con el proveedor de LLM."""


class LLMProvider(ABC):
    """Interfaz que debe cumplir cualquier proveedor (Gemini, Ollama, etc.)."""

    @abstractmethod
    def generate(
        self,
        system: str,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse: ...
