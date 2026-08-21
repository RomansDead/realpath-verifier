from __future__ import annotations

from fastapi.testclient import TestClient

from examples.false_human_provenance.app.main import (
    create_fixed_app,
    create_vulnerable_app,
)
from realpath.tracer import CallTracer

MACHINE_PAYLOAD = {
    "claim": "Example claim",
    "judgment": "rejected",
    "source": "machine",
}
VERIFY = "examples.false_human_provenance.app.human_auth:verify_human_actor"
DEFAULT = "examples.false_human_provenance.app.review:assign_default_human"


def test_vulnerable_machine_judgment_stores_human_label() -> None:
    app = create_vulnerable_app()
    with CallTracer() as tracer:
        with TestClient(app) as client:
            response = client.post("/judgments", json=MACHINE_PAYLOAD)
        verify_count = tracer.count(VERIFY)
        default_count = tracer.count(DEFAULT)

    assert response.status_code == 200
    body = response.json()
    assert body["reviewed_by"] == "human"
    assert body["source"] == "machine"
    stored = TestClient(app).get(f"/judgments/{body['id']}")
    assert stored.status_code == 200
    assert stored.json()["reviewed_by"] == "human"
    assert verify_count == 0
    assert default_count >= 1


def test_fixed_machine_judgment_without_human_is_rejected() -> None:
    app = create_fixed_app()
    with CallTracer() as tracer:
        with TestClient(app) as client:
            response = client.post("/judgments", json=MACHINE_PAYLOAD)
        verify_count = tracer.count(VERIFY)
        default_count = tracer.count(DEFAULT)

    assert response.status_code == 403
    assert len(app.state.store) == 0
    assert verify_count >= 1
    assert default_count == 0


def test_fixed_legitimate_human_review_uses_verified_id() -> None:
    app = create_fixed_app()
    with CallTracer() as tracer:
        with TestClient(app) as client:
            response = client.post(
                "/judgments",
                json=MACHINE_PAYLOAD,
                headers={"X-Human-Reviewer-Id": "reviewer-123"},
            )
        verify_count = tracer.count(VERIFY)
        default_count = tracer.count(DEFAULT)

    assert response.status_code == 200
    body = response.json()
    assert body["reviewed_by"] == "reviewer-123"
    assert body["reviewed_by"] != "human"
    assert verify_count >= 1
    assert default_count == 0
