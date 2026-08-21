from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from realpath.errors import ConfigError

_SUPPORTED_METHODS = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE"})


class ApplicationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    factory: str | None = None
    app: str | None = None

    @model_validator(mode="after")
    def exactly_one_entry(self) -> ApplicationConfig:
        has_factory = bool(self.factory)
        has_app = bool(self.app)
        if has_factory == has_app:
            raise ValueError(
                "Specify exactly one of application.factory or application.app."
            )
        return self

    @property
    def ref(self) -> str:
        return self.factory or self.app or ""


class RequestConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    method: str = "GET"
    path: str
    headers: dict[str, str] = Field(default_factory=dict)
    query: dict[str, Any] = Field(default_factory=dict)
    json_body: dict[str, Any] | list[Any] | None = Field(default=None, alias="json")

    @field_validator("method")
    @classmethod
    def normalize_method(cls, value: str) -> str:
        method = value.upper()
        if method not in _SUPPORTED_METHODS:
            raise ValueError(
                f"Unsupported HTTP method {value!r}. "
                f"Use one of: {', '.join(sorted(_SUPPORTED_METHODS))}."
            )
        return method

    @field_validator("path")
    @classmethod
    def path_required(cls, value: str) -> str:
        if not value or not value.startswith("/"):
            raise ValueError("request.path must be a path beginning with '/'")
        return value

    @field_validator("headers", mode="before")
    @classmethod
    def stringify_headers(cls, value: Any) -> dict[str, str]:
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise ValueError("request.headers must be a mapping")
        return {str(k): str(v) for k, v in value.items()}


class JsonExpect(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contains: dict[str, Any] | None = None


class ExpectConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    status: int
    json_body: JsonExpect | None = Field(default=None, alias="json")
    body_contains: str | None = None


class RuntimeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    required_calls: list[str] = Field(default_factory=list)
    forbidden_calls: list[str] = Field(default_factory=list)
    ordered_calls: list[str] = Field(default_factory=list)


class CheckConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    request: RequestConfig
    expect: ExpectConfig
    runtime: RuntimeConfig = Field(default_factory=RuntimeConfig)

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("checks[].name must not be empty")
        return value


class ExecutionConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: str = "inprocess"
    isolation: str = "per_check"

    @field_validator("mode")
    @classmethod
    def supported_mode(cls, value: str) -> str:
        mode = value.strip().lower()
        if mode not in {"inprocess", "server"}:
            raise ValueError("execution.mode must be 'inprocess' or 'server'")
        return mode

    @field_validator("isolation")
    @classmethod
    def supported_isolation(cls, value: str) -> str:
        isolation = value.strip().lower()
        if isolation not in {"per_check", "shared"}:
            raise ValueError("execution.isolation must be 'per_check' or 'shared'")
        return isolation


class RealPathConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = 1
    application: ApplicationConfig
    execution: ExecutionConfig = Field(default_factory=ExecutionConfig)
    checks: list[CheckConfig]

    @field_validator("version")
    @classmethod
    def supported_version(cls, value: int) -> int:
        if value != 1:
            raise ValueError(f"Unsupported config version: {value}. Expected 1.")
        return value

    @field_validator("checks")
    @classmethod
    def at_least_one_check(cls, value: list[CheckConfig]) -> list[CheckConfig]:
        if not value:
            raise ValueError("checks must contain at least one check")
        return value


def _format_validation_error(exc: ValidationError) -> str:
    lines: list[str] = []
    for error in exc.errors():
        loc = ".".join(str(part) for part in error["loc"])
        msg = error["msg"]
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, ") :]
        if loc:
            lines.append(f"{loc} {msg}")
        else:
            lines.append(msg)
    return "Configuration error:\n" + "\n".join(lines)


def load_config(path: str | Path) -> RealPathConfig:
    config_path = Path(path)
    if not config_path.is_file():
        raise ConfigError(f"Configuration error:\nFile not found: {config_path}")
    try:
        raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigError(f"Configuration error:\nInvalid YAML in {config_path}") from exc
    if not isinstance(raw, dict):
        raise ConfigError("Configuration error:\nTop-level YAML value must be a mapping")
    try:
        return RealPathConfig.model_validate(raw)
    except ValidationError as exc:
        raise ConfigError(_format_validation_error(exc)) from exc
