from __future__ import annotations

import logging
from dataclasses import dataclass, field

from llm.base import LLMProvider, Message, ToolSpec
from tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

DEFAULT_MAX_STEPS = 15


@dataclass
class ToolCallRecord:
    name: str
    arguments: dict
    output: str
    is_error: bool


@dataclass
class AgentResult:
    agent: str
    output: str
    finished_reason: str  # "completed" o "max_steps"
    steps: int
    tool_calls: list[ToolCallRecord] = field(default_factory=list)
    messages: list[Message] = field(default_factory=list)

    @property
    def completed(self) -> bool:
        return self.finished_reason == "completed"


class Agent:
    def __init__(
        self,
        name: str,
        system_prompt: str,
        llm: LLMProvider,
        tools: ToolRegistry,
        max_steps: int = DEFAULT_MAX_STEPS,
    ):
        self.name = name
        self.system_prompt = system_prompt
        self.llm = llm
        self.tools = tools
        self.max_steps = max_steps

    def run(self, task: str) -> AgentResult:
        messages = [Message(role="user", content=task)]
        specs = [
            ToolSpec(t.name, t.description, t.parameters) for t in self.tools.tools()
        ]
        records: list[ToolCallRecord] = []
        last_text = ""

        for step in range(1, self.max_steps + 1):
            response = self.llm.generate(self.system_prompt, messages, specs)
            last_text = response.content
            messages.append(
                Message(
                    role="assistant",
                    content=response.content,
                    tool_calls=response.tool_calls,
                )
            )

            if not response.tool_calls:
                logger.info("[%s] terminó en %d pasos", self.name, step)
                return AgentResult(
                    self.name, response.content, "completed", step, records, messages
                )

            for call in response.tool_calls:
                output = self.tools.execute(call.name, call.arguments)
                logger.info(
                    "[%s] %s(%s) -> %s",
                    self.name,
                    call.name,
                    call.arguments,
                    "ERROR" if output.is_error else "ok",
                )
                records.append(
                    ToolCallRecord(
                        call.name, call.arguments, output.content, output.is_error
                    )
                )
                messages.append(
                    Message(
                        role="tool",
                        content=output.content,
                        tool_call_id=call.id,
                        tool_name=call.name,
                        is_error=output.is_error,
                    )
                )

        logger.warning("[%s] alcanzó el máximo de %d pasos", self.name, self.max_steps)
        return AgentResult(
            self.name, last_text, "max_steps", self.max_steps, records, messages
        )
