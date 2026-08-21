from __future__ import annotations

from .models import Memory
from .owner_scope import OwnerScope
from .repository import MemoryRepository


class MemoryNotFound(Exception):
    """Raised when a memory id is not in the store."""


class MemoryService:
    """Secure application service: load the resource, then require ownership.

    This is the correctly wired path. The vulnerable production route does
    not call it.
    """

    def __init__(
        self,
        repository: MemoryRepository,
        owner_scope: OwnerScope,
    ) -> None:
        self._repository = repository
        self._owner_scope = owner_scope

    def get_memory_for_user(self, memory_id: str, user_id: str) -> Memory:
        memory = self._repository.get_by_id(memory_id)
        if memory is None:
            raise MemoryNotFound(memory_id)
        self._owner_scope.enforce(user_id, memory.owner_id)
        return memory
