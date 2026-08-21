from __future__ import annotations

from fastapi import FastAPI
from starlette.testclient import TestClient

from realpath.tracer import CallTracer, matches_call


def called_function() -> str:
    return "ok"


def never_called_function() -> str:
    return "nope"


class Marker:
    def ping(self) -> str:
        return called_function()


def test_exact_match_and_wildcard() -> None:
    assert matches_call("pkg.mod:Class.method", "pkg.mod:Class.method")
    assert not matches_call("pkg.mod:Class.method", "pkg.mod:Other.method")
    assert matches_call("pkg.mod:Class.method", "pkg.mod:*")
    assert not matches_call("pkg.other:Class.method", "pkg.mod:*")


def test_direct_call_is_counted() -> None:
    with CallTracer() as tracer:
        called_function()
    identity = f"{__name__}:called_function"
    assert tracer.count(identity) == 1
    assert tracer.count(f"{__name__}:never_called_function") == 0


def test_method_call_is_counted() -> None:
    with CallTracer() as tracer:
        Marker().ping()
    assert tracer.count(f"{__name__}:Marker.ping") == 1
    assert tracer.count(f"{__name__}:called_function") == 1


def test_profile_hooks_are_restored() -> None:
    import sys
    import threading

    sys.setprofile(None)
    threading.setprofile(None)
    with CallTracer():
        called_function()
    assert sys.getprofile() is None
    getter = getattr(threading, "getprofile", None)
    if getter is not None:
        assert getter() is None


def test_calibration_observes_sentinel() -> None:
    from realpath.sentinel import realpath_trace_sentinel
    from realpath.targets import resolve_target

    resolved = resolve_target("realpath.sentinel:realpath_trace_sentinel")
    with CallTracer(watch=[resolved]) as tracer:
        assert tracer.calibrated is True
        realpath_trace_sentinel()
        assert tracer.count_resolved(resolved) >= 1


def test_testclient_request_calls_are_observed() -> None:
    """Calls made while handling a TestClient request must appear in the trace.

    This is the critical case: Starlette may run the app in another thread.
    """
    app = FastAPI()

    @app.get("/ping")
    def ping() -> dict[str, str]:
        Marker().ping()
        return {"ok": "yes"}

    with CallTracer() as tracer:
        with TestClient(app) as client:
            response = client.get("/ping")
        observed_marker = tracer.count(f"{__name__}:Marker.ping")
        observed_fn = tracer.count(f"{__name__}:called_function")

    assert response.status_code == 200
    assert observed_marker >= 1
    assert observed_fn >= 1
