from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Memory:
    """A per-user private resource."""

    id: str
    owner_id: str
    content: str

    def to_dict(self) -> dict[str, str]:
        return {
            "id": self.id,
            "owner_id": self.owner_id,
            "content": self.content,
        }
