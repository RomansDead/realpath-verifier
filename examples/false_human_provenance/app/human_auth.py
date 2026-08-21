from __future__ import annotations

# Stand-in only: a header is not production-grade authentication.
# In this example, human provenance is valid only if verify_human_actor()
# executes successfully against a known reviewer identity.

KNOWN_REVIEWERS = frozenset({"reviewer-123"})


class HumanAuthError(Exception):
    """Raised when no authenticated human actor can be established."""


def verify_human_actor(reviewer_id: str | None) -> str:
    """Application-defined human-review boundary.

    Rejects missing identity and values that are not a known reviewer.
    The literal string "human" is not a verified actor.
    """
    if not reviewer_id:
        raise HumanAuthError("missing reviewer identity")
    if reviewer_id not in KNOWN_REVIEWERS:
        raise HumanAuthError("invalid reviewer identity")
    return reviewer_id
