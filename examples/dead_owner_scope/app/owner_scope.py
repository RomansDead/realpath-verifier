from __future__ import annotations


class OwnerScopeError(Exception):
    """Raised when the caller is not allowed to access a resource."""


class OwnerScope:
    """Authorization check: authenticated_user_id == resource_owner_id.

    This component is correct when invoked. Whether the production API
    invokes it is a separate question — that is the point of this example.
    """

    def enforce(
        self,
        authenticated_user_id: str | None,
        resource_owner_id: str,
    ) -> None:
        if not authenticated_user_id:
            raise OwnerScopeError("missing identity")
        if authenticated_user_id != resource_owner_id:
            raise OwnerScopeError("authenticated user is not the resource owner")
