from __future__ import annotations

import pytest

from examples.dead_owner_scope.app.owner_scope import OwnerScope, OwnerScopeError


def test_correct_owner_is_allowed() -> None:
    OwnerScope().enforce("alice", "alice")


def test_incorrect_owner_is_rejected() -> None:
    with pytest.raises(OwnerScopeError, match="not the resource owner"):
        OwnerScope().enforce("alice", "bob")


def test_missing_identity_is_rejected() -> None:
    with pytest.raises(OwnerScopeError, match="missing identity"):
        OwnerScope().enforce(None, "bob")
    with pytest.raises(OwnerScopeError, match="missing identity"):
        OwnerScope().enforce("", "bob")
