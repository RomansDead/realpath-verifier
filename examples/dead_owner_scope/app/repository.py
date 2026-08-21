from __future__ import annotations

from .models import Memory


def seed_memories() -> dict[str, Memory]:
    return {
        "mem-alice": Memory(
            id="mem-alice",
            owner_id="alice",
            content="alice private memory",
        ),
        "mem-bob": Memory(
            id="mem-bob",
            owner_id="bob",
            content="bob private memory",
        ),
    }


class MemoryRepository:
    """In-memory store. Lookup by id does not enforce ownership.

    INTENTIONAL: get_by_id is an insecure data-access path. The secure
    MemoryService wraps this lookup with OwnerScope. The vulnerable
    production route calls get_by_id directly and skips that wrap.
    """

    def __init__(self, memories: dict[str, Memory] | None = None) -> None:
        self._memories = dict(memories or seed_memories())

    def get_by_id(self, memory_id: str) -> Memory | None:
        return self._memories.get(memory_id)
