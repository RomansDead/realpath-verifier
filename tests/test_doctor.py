from __future__ import annotations

from realpath.doctor import run_doctor
from realpath.tracer import CallTracer


def test_doctor_healthy() -> None:
    checks, environment, code = run_doctor()
    assert code in {0, 2}
    names = [item.name for item in checks]
    assert "Package import" in names
    assert "In-process tracer" in names
    assert "Threaded tracer" in names
    assert "ASGI TestClient tracing" in names
    assert "Local server tracing" in names
    required = [item for item in checks if item.name != "Local server tracing"]
    assert all(item.status == "PASS" for item in required)
    server = next(item for item in checks if item.name == "Local server tracing")
    assert server.status in {"PASS", "UNAVAILABLE"}
    if all(item.status == "PASS" for item in required) and server.status != "FAIL":
        assert environment == "HEALTHY"
        assert code == 0


def test_doctor_detects_broken_calibration() -> None:
    previous = CallTracer.calibration_hook
    CallTracer.calibration_hook = lambda: None
    try:
        checks, environment, code = run_doctor()
        assert code == 2
        assert environment == "UNHEALTHY"
        tracer = next(item for item in checks if "tracer" in item.name.lower() and "server" not in item.name.lower() and "TestClient" not in item.name)
        assert tracer.status == "FAIL"
    finally:
        CallTracer.calibration_hook = previous
