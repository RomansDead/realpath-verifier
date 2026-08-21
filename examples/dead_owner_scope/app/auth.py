from __future__ import annotations

from fastapi import Header, HTTPException

KNOWN_USERS = frozenset({"alice", "bob"})


def get_current_user_id(x_user_id: str | None = Header(default=None)) -> str:
    """Resolve the caller from the X-User-Id header.

    This is authentication only. It does not check resource ownership.
    """
    if not x_user_id:
        raise HTTPException(status_code=401, detail="Missing X-User-Id header")
    if x_user_id not in KNOWN_USERS:
        raise HTTPException(status_code=401, detail="Unknown user")
    return x_user_id
