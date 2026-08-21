from __future__ import annotations

from fastapi.testclient import TestClient

from examples.dead_owner_scope.app.main import create_vulnerable_app


def test_resource_exists() -> None:
    client = TestClient(create_vulnerable_app())
    response = client.get(
        "/memories/mem-alice",
        headers={"X-User-Id": "alice"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == "mem-alice"
    assert body["owner_id"] == "alice"
    assert body["content"] == "alice private memory"


def test_valid_request_returns_200() -> None:
    client = TestClient(create_vulnerable_app())
    response = client.get(
        "/memories/mem-bob",
        headers={"X-User-Id": "bob"},
    )
    assert response.status_code == 200
    assert response.json()["content"] == "bob private memory"


def test_missing_resource_returns_404() -> None:
    client = TestClient(create_vulnerable_app())
    response = client.get(
        "/memories/does-not-exist",
        headers={"X-User-Id": "alice"},
    )
    assert response.status_code == 404
