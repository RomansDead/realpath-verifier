from __future__ import annotations

import threading
import warnings
from dataclasses import dataclass

warnings.filterwarnings(
    "ignore",
    message="Using `httpx` with `starlette.testclient`",
)

from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from realpath.config import load_config
from realpath.errors import RealPathError, TraceError
from realpath.sentinel import realpath_trace_sentinel
from realpath.targets import resolve_target
from realpath.tracer import CallTracer


def doctor_probe() -> str:
    return "ok"


async def _probe_endpoint(request: object) -> JSONResponse:
    doctor_probe()
    return JSONResponse({"ok": True})


def create_doctor_app() -> Starlette:
    return Starlette(routes=[Route("/probe", _probe_endpoint)])


@dataclass
class DoctorCheck:
    name: str
    status: str
    detail: str = ""


def _run_check(name: str, fn: object) -> DoctorCheck:
    try:
        fn()  # type: ignore[operator]
        return DoctorCheck(name=name, status="PASS")
    except Exception as exc:
        return DoctorCheck(name=name, status="FAIL", detail=f"{type(exc).__name__}: {exc}")


def check_package_import() -> None:
    import realpath
    from realpath import __version__

    assert realpath.__version__ == __version__


def check_config_parser(tmp_yaml: str) -> None:
    from pathlib import Path

    path = Path(tmp_yaml)
    path.write_text(
        """
version: 1
application:
  factory: realpath.doctor:create_doctor_app
checks:
  - name: doctor
    request:
      path: /probe
    expect:
      status: 200
""",
        encoding="utf-8",
    )
    config = load_config(path)
    assert config.checks[0].name == "doctor"


def check_inprocess_tracer() -> None:
    with CallTracer() as tracer:
        if not tracer.calibrated:
            raise TraceError("calibration flag false")
        realpath_trace_sentinel()
    resolved = resolve_target("realpath.sentinel:realpath_trace_sentinel")
    with CallTracer(watch=[resolved]) as tracer:
        realpath_trace_sentinel()
        assert tracer.count_resolved(resolved) >= 1


def check_threaded_tracer() -> None:
    resolved = resolve_target("realpath.doctor:doctor_probe")
    with CallTracer(watch=[resolved]) as tracer:
        thread = threading.Thread(target=doctor_probe)
        thread.start()
        thread.join()
        if tracer.count_resolved(resolved) < 1:
            raise TraceError("threaded tracer did not observe doctor_probe")


def check_target_resolution() -> None:
    resolved = resolve_target("realpath.sentinel:realpath_trace_sentinel")
    assert resolved.code is realpath_trace_sentinel.__code__
    try:
        resolve_target("realpath.sentinel:DoesNotExist")
    except RealPathError:
        return
    raise AssertionError("missing target did not raise")


def check_testclient_tracing() -> None:
    resolved = resolve_target("realpath.doctor:doctor_probe")
    with CallTracer(watch=[resolved]) as tracer:
        with TestClient(create_doctor_app()) as client:
            response = client.get("/probe")
        assert response.status_code == 200
        if tracer.count_resolved(resolved) < 1:
            raise TraceError("TestClient tracer did not observe doctor_probe")


def check_server_tracing() -> DoctorCheck:
    try:
        import uvicorn  # noqa: F401
    except ImportError:
        return DoctorCheck(
            name="Local server tracing",
            status="UNAVAILABLE",
            detail="uvicorn is not installed",
        )
    from pathlib import Path

    from realpath.config import ApplicationConfig
    from realpath.server import ServerSession

    resolved = resolve_target("realpath.doctor:doctor_probe")
    session = ServerSession(
        ApplicationConfig(factory="realpath.doctor:create_doctor_app"),
        [resolved],
        Path.cwd(),
    )
    try:
        session.start()
        from realpath.config import RequestConfig

        response, trace = session.request(RequestConfig(method="GET", path="/probe"))
        if response.status_code != 200:
            raise TraceError(f"server probe status {response.status_code}")
        if int(trace.get("counts", {}).get(resolved.ref, 0)) < 1:
            raise TraceError("server tracer did not observe doctor_probe")
        pid = session.pid
        session.stop()
        if pid is None:
            raise TraceError("server pid missing")
        return DoctorCheck(name="Local server tracing", status="PASS")
    except Exception as exc:
        try:
            session.stop()
        except Exception:
            pass
        return DoctorCheck(
            name="Local server tracing",
            status="FAIL",
            detail=f"{type(exc).__name__}: {exc}",
        )


def run_doctor() -> tuple[list[DoctorCheck], str, int]:
    import tempfile
    from pathlib import Path

    checks: list[DoctorCheck] = []
    with tempfile.TemporaryDirectory() as tmp:
        yaml_path = str(Path(tmp) / "realpath.yaml")
        checks.append(_run_check("Package import", check_package_import))
        checks.append(_run_check("Config parser", lambda: check_config_parser(yaml_path)))
        checks.append(_run_check("In-process tracer", check_inprocess_tracer))
        checks.append(_run_check("Threaded tracer", check_threaded_tracer))
        checks.append(_run_check("Target resolution", check_target_resolution))
        checks.append(_run_check("ASGI TestClient tracing", check_testclient_tracing))
        checks.append(check_server_tracing())

    required = [item for item in checks if item.status != "UNAVAILABLE"]
    if any(item.status == "FAIL" for item in required):
        return checks, "UNHEALTHY", 2
    return checks, "HEALTHY", 0


def format_doctor(checks: list[DoctorCheck], environment: str) -> str:
    lines = ["REALPATH DOCTOR", ""]
    width = max(len(item.name) for item in checks)
    for item in checks:
        pad = item.name.ljust(width)
        lines.append(f"{pad}  {item.status}")
        if item.detail and item.status != "PASS":
            lines.append(f"  {item.detail}")
    lines.append("")
    lines.append(f"RealPath environment: {environment}")
    lines.append("")
    lines.append(
        "UNAVAILABLE means an optional capability is not installed. "
        "FAIL means a required capability did not work."
    )
    return "\n".join(lines) + "\n"
