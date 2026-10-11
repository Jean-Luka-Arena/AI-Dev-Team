from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Sequence

from .terminal import CommandRunner

DEFAULT_TEST_COMMAND = "pytest -q --tb=short"

_COUNT_RE = re.compile(
    r"(\d+) (passed|failed|errors?|skipped|xfailed|xpassed|deselected)"
)
_DURATION_RE = re.compile(r"\bin \d+(\.\d+)?s\b")
_FAILED_RE = re.compile(r"^(?:FAILED|ERROR) (\S+)", re.MULTILINE)


@dataclass
class SuiteResult:
    status: str  # "OK" o "ERROR"
    passed: int
    failed: int
    errors: int
    skipped: int
    failures: list[str] = field(default_factory=list)
    exit_code: int | None = None
    timed_out: bool = False
    output: str = ""

    @property
    def total(self) -> int:
        return self.passed + self.failed + self.errors

    def to_text(self) -> str:
        lines = [
            f"Tests ejecutados: {self.total}",
            f"Exitosos: {self.passed}",
            f"Fallidos: {self.failed + self.errors}",
            f"Estado: {self.status}",
        ]
        if self.timed_out:
            lines.append("Los tests excedieron el tiempo límite.")
        if self.failures:
            lines.append("Tests con falla:")
            lines.extend(f"- {name}" for name in self.failures)
        if self.status != "OK":
            lines.append(f"Salida:\n{self.output}")
        return "\n".join(lines)


def parse_pytest_counts(output: str) -> dict[str, int]:
    for line in reversed(output.strip().splitlines()):
        if _DURATION_RE.search(line):
            counts: dict[str, int] = {}
            for number, label in _COUNT_RE.findall(line):
                label = "errors" if label.startswith("error") else label
                counts[label] = counts.get(label, 0) + int(number)
            return counts
    return {}


def run_tests(
    runner: CommandRunner, command: str | Sequence[str] = DEFAULT_TEST_COMMAND
) -> SuiteResult:
    result = runner.run_command(command)
    output = (result.stdout + "\n" + result.stderr).strip()
    counts = parse_pytest_counts(output)
    return SuiteResult(
        status="OK" if result.ok else "ERROR",
        passed=counts.get("passed", 0),
        failed=counts.get("failed", 0),
        errors=counts.get("errors", 0),
        skipped=counts.get("skipped", 0),
        failures=_FAILED_RE.findall(output),
        exit_code=result.exit_code,
        timed_out=result.timed_out,
        output=output,
    )
