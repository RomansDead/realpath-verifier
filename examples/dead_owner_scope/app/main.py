from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException

from .auth import get_current_user_id
from .owner_scope import OwnerScope, OwnerScopeError
from .repository import MemoryRepository
from .service import MemoryNotFound, MemoryService


def create_vulnerable_app() -> FastAPI:
    """Production route authenticates, then loads by id with no ownership check."""
    repository = MemoryRepository()
    app = FastAPI(
        title="RealPath example (vulnerable)",
        description="OwnerScope exists but is not on the production request path.",
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/memories/{memory_id}")
    def get_memory(
        memory_id: str,
        user_id: str = Depends(get_current_user_id),
    ) -> dict[str, str]:
        # INTENTIONALLY VULNERABLE production handler.
        # OwnerScope is implemented and used by MemoryService. This HTTP
        # handler never calls either of them.
        del user_id
        memory = repository.get_by_id(memory_id)
        if memory is None:
            raise HTTPException(status_code=404, detail="Memory not found")
        return memory.to_dict()

    return app


def create_fixed_app() -> FastAPI:
    """Production route goes through MemoryService / OwnerScope.enforce."""
    repository = MemoryRepository()
    service = MemoryService(repository=repository, owner_scope=OwnerScope())
    app = FastAPI(
        title="RealPath example (fixed)",
        description="Production request path invokes OwnerScope.enforce.",
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/memories/{memory_id}")
    def get_memory(
        memory_id: str,
        user_id: str = Depends(get_current_user_id),
    ) -> dict[str, str]:
        try:
            memory = service.get_memory_for_user(memory_id, user_id)
        except MemoryNotFound:
            raise HTTPException(status_code=404, detail="Memory not found") from None
        except OwnerScopeError:
            raise HTTPException(status_code=403, detail="Forbidden") from None
        return memory.to_dict()

    return app


# Default ASGI object for `application.app` loading and `uvicorn ...:app`.
app = create_vulnerable_app()
