from __future__ import annotations

from .models import Judgment


class JudgmentStore:
    """In-memory judgment records. No database server."""

    def __init__(self) -> None:
        self._records: dict[str, Judgment] = {}
        self._next = 1

    def add(
        self,
        *,
        claim: str,
        judgment: str,
        source: str,
        reviewed_by: str,
    ) -> Judgment:
        record_id = f"j-{self._next}"
        self._next += 1
        record = Judgment(
            id=record_id,
            claim=claim,
            judgment=judgment,
            source=source,
            reviewed_by=reviewed_by,
        )
        self._records[record_id] = record
        return record

    def get(self, judgment_id: str) -> Judgment | None:
        return self._records.get(judgment_id)

    def __len__(self) -> int:
        return len(self._records)
