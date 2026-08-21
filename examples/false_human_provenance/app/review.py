from __future__ import annotations

DEFAULT_REVIEWER = "human"


def assign_default_human() -> str:
    """Unsafe fallback used only by the vulnerable factory.

    INTENTIONALLY VULNERABLE:
    Missing reviewer identity is incorrectly converted into apparent
    human provenance.
    """
    return DEFAULT_REVIEWER
