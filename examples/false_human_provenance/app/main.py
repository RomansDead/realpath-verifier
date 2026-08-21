from __future__ import annotations

from fastapi import FastAPI, Header, HTTPException

from .human_auth import HumanAuthError, verify_human_actor
from .judgment_store import JudgmentStore
from .review import assign_default_human


def _payload_fields(payload: dict[str, object]) -> tuple[str, str, str]:
    claim = str(payload.get("claim", ""))
    judgment = str(payload.get("judgment", ""))
    source = str(payload.get("source", ""))
    if not claim or not judgment or not source:
        raise HTTPException(status_code=400, detail="claim, judgment, and source are required")
    return claim, judgment, source


def create_vulnerable_app() -> FastAPI:
    """Machine output can be stored as reviewed_by='human' with no human actor."""
    store = JudgmentStore()
    app = FastAPI(
        title="False human provenance (vulnerable)",
        description="Missing reviewer identity is labeled as human.",
    )
    app.state.store = store

    @app.post("/judgments")
    def create_judgment(
        payload: dict[str, object],
        x_human_reviewer_id: str | None = Header(default=None),
    ) -> dict[str, str]:
        claim, judgment, source = _payload_fields(payload)
        # INTENTIONALLY VULNERABLE:
        # Missing reviewer identity is incorrectly converted into apparent
        # human provenance. verify_human_actor is never called.
        reviewed_by = x_human_reviewer_id or assign_default_human()
        record = store.add(
            claim=claim,
            judgment=judgment,
            source=source,
            reviewed_by=reviewed_by,
        )
        return record.to_dict()

    @app.get("/judgments/{judgment_id}")
    def get_judgment(judgment_id: str) -> dict[str, str]:
        record = store.get(judgment_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Judgment not found")
        return record.to_dict()

    return app


def create_fixed_app() -> FastAPI:
    """Human provenance requires verify_human_actor; no default 'human' label."""
    store = JudgmentStore()
    app = FastAPI(
        title="False human provenance (fixed)",
        description="Machine judgments need a verified human actor to be stored as reviewed.",
    )
    app.state.store = store

    @app.post("/judgments")
    def create_judgment(
        payload: dict[str, object],
        x_human_reviewer_id: str | None = Header(default=None),
    ) -> dict[str, str]:
        claim, judgment, source = _payload_fields(payload)
        try:
            reviewed_by = verify_human_actor(x_human_reviewer_id)
        except HumanAuthError:
            raise HTTPException(status_code=403, detail="Forbidden") from None
        record = store.add(
            claim=claim,
            judgment=judgment,
            source=source,
            reviewed_by=reviewed_by,
        )
        return record.to_dict()

    @app.get("/judgments/{judgment_id}")
    def get_judgment(judgment_id: str) -> dict[str, str]:
        record = store.get(judgment_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Judgment not found")
        return record.to_dict()

    return app


app = create_vulnerable_app()
