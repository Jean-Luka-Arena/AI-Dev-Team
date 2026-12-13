from __future__ import annotations

import itertools
from typing import Sequence

from .base import LLMError, LLMProvider, LLMResponse, Message, ToolCall, ToolSpec

_ids = itertools.count(1)


def call(name: str, **arguments) -> ToolCall:
    """Crea un pedido de herramienta con id automático."""
    return ToolCall(id=f"call_{next(_ids)}", name=name, arguments=arguments)


def say(text: str) -> LLMResponse:
    """Respuesta final de texto, sin herramientas."""
    return LLMResponse(content=text)


def use(*calls: ToolCall) -> LLMResponse:
    """Respuesta que pide ejecutar una o más herramientas."""
    return LLMResponse(tool_calls=list(calls))


class FakeLLM(LLMProvider):
    """LLM de prueba: devuelve respuestas programadas en orden y registra lo que recibe."""

    def __init__(self, responses: Sequence[LLMResponse]):
        self._responses = list(responses)
        self.calls: list[list[Message]] = []  # mensajes recibidos en cada llamada
        self.last_system: str = ""
        self.last_tools: list[ToolSpec] = []

    def generate(self, system, messages, tools) -> LLMResponse:
        self.calls.append(list(messages))  # copia: el agente sigue agregando mensajes
        self.last_system = system
        self.last_tools = list(tools)
        if not self._responses:
            raise LLMError("FakeLLM se quedó sin respuestas programadas")
        return self._responses.pop(0)
