from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class CallResult:
    target: str
    observed_count: int
    status: str
    expected: str
    module: str | None = None
    qualname: str | None = None
    filename: str | None = None
    first_lineno: int | None = None
    first_event_index: int | None = None
    last_event_index: int | None = None


@dataclass
class OrderedStep:
    target: str
    first_event_index: int | None
    status: str


@dataclass
class OrderedResult:
    status: str
    steps: list[OrderedStep] = field(default_factory=list)
    reason: str = ""


@dataclass
class BehaviorResult:
    expected_status: int
    observed_status: int | None
    status: str
    failures: list[str] = field(default_factory=list)
    json_contains: dict[str, Any] | None = None
    body_contains: str | None = None


@dataclass
class CheckResult:
    name: str
    status: str
    behavior: BehaviorResult
    required_calls: list[CallResult]
    forbidden_calls: list[CallResult]
    ordered_calls: OrderedResult
    reason: str
    request_method: str
    request_path: str
    observed_counts: dict[str, int] = field(default_factory=dict)
    event_count: int = 0
    calibrated: bool = True


@dataclass
class RunResult:
    status: str
    application: str
    checks: list[CheckResult]
    execution_mode: str = "inprocess"
    isolation: str = "per_check"
    error_message: str | None = None
    python_version: str = ""
    platform: str = ""
