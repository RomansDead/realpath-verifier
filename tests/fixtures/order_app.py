from __future__ import annotations

from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route


def alpha() -> None:
    return None


def beta() -> None:
    return None


async def forward(request: object) -> JSONResponse:
    alpha()
    beta()
    return JSONResponse({"order": "alpha-beta"})


async def reverse(request: object) -> JSONResponse:
    beta()
    alpha()
    return JSONResponse({"order": "beta-alpha"})


async def alpha_only(request: object) -> JSONResponse:
    alpha()
    return JSONResponse({"order": "alpha"})


def create_app() -> Starlette:
    return Starlette(
        routes=[
            Route("/forward", forward, methods=["GET"]),
            Route("/reverse", reverse, methods=["GET"]),
            Route("/alpha", alpha_only, methods=["GET"]),
        ]
    )


app = create_app()
