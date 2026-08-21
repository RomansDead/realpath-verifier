from __future__ import annotations


class RealPathError(Exception):
    """Configuration or execution error (CLI exit code 2)."""

    exit_code = 2


class ConfigError(RealPathError):
    """The YAML file is missing, malformed, or fails validation."""


class LoadError(RealPathError):
    """The configured application could not be imported or is not ASGI-callable."""


class TargetError(RealPathError):
    """A configured runtime target could not be resolved or is untraceable."""


class TraceError(RealPathError):
    """The runtime tracer could not prove it is functioning."""


class ServerError(RealPathError):
    """Local server-mode execution failed."""
