from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Judgment:
    id: str
    claim: str
    judgment: str
    source: str
    reviewed_by: str

    def to_dict(self) -> dict[str, str]:
        return {
            "id": self.id,
            "claim": self.claim,
            "judgment": self.judgment,
            "source": self.source,
            "reviewed_by": self.reviewed_by,
        }
