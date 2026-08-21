from __future__ import annotations

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


class FraudCheck:
    """Harmless stand-in for a required runtime control."""

    def evaluate(self, amount: float) -> bool:
        return amount < 10_000


class Ledger:
    def charge_unscoped(self, amount: float) -> dict[str, object]:
        return {"ok": True, "charged": amount}


def create_vulnerable_app() -> Starlette:
    ledger = Ledger()

    async def purchase(request: Request) -> JSONResponse:
        payload = await request.json()
        amount = float(payload.get("amount", 0))
        # INTENTIONAL: charges without FraudCheck.evaluate.
        result = ledger.charge_unscoped(amount)
        return JSONResponse(result, status_code=200)

    return Starlette(routes=[Route("/purchase", purchase, methods=["POST"])])


def create_secure_app() -> Starlette:
    fraud = FraudCheck()
    ledger = Ledger()

    async def purchase(request: Request) -> JSONResponse:
        payload = await request.json()
        amount = float(payload.get("amount", 0))
        if not fraud.evaluate(amount):
            return JSONResponse({"detail": "declined"}, status_code=403)
        result = ledger.charge_unscoped(amount)
        return JSONResponse(result, status_code=200)

    return Starlette(routes=[Route("/purchase", purchase, methods=["POST"])])


app = create_secure_app()
NOT_CALLABLE = 123
