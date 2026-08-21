from __future__ import annotations

_SENSITIVE_FRAGMENTS = (
    "authorization",
    "cookie",
    "token",
    "secret",
    "password",
    "api-key",
    "apikey",
    "x-api-key",
    "x-amz-security",
)


def is_sensitive_header(name: str) -> bool:
    lowered = name.lower()
    return any(fragment in lowered for fragment in _SENSITIVE_FRAGMENTS)


def header_names(headers: dict[str, str] | None) -> list[str]:
    if not headers:
        return []
    return list(headers.keys())


def redacted_headers_present(headers: dict[str, str] | None) -> list[str]:
    return header_names(headers)
