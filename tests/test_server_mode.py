from __future__ import annotations

from pathlib import Path

from realpath.runner import run_path
from realpath.server import ServerSession

ROOT = Path(__file__).resolve().parents[1]
PAYMENT = ROOT / "tests/fixtures/payment_app"


def test_server_mode_pass_and_fail(tmp_path: Path) -> None:
    secure = tmp_path / "secure.yaml"
    secure.write_text(
        (PAYMENT / "realpath.secure.yaml").read_text(encoding="utf-8").replace(
            "checks:",
            "execution:\n  mode: server\n  isolation: per_check\n\nchecks:",
            1,
        ),
        encoding="utf-8",
    )
    vulnerable = tmp_path / "vulnerable.yaml"
    vulnerable.write_text(
        (PAYMENT / "realpath.vulnerable.yaml").read_text(encoding="utf-8").replace(
            "checks:",
            "execution:\n  mode: server\n  isolation: per_check\n\nchecks:",
            1,
        ),
        encoding="utf-8",
    )
    pass_result = run_path(secure)
    assert pass_result.status == "pass"
    assert pass_result.execution_mode == "server"
    assert pass_result.checks[0].required_calls[0].observed_count >= 1
    assert pass_result.checks[0].calibrated is True

    fail_result = run_path(vulnerable)
    assert fail_result.status == "fail"
    assert fail_result.checks[0].behavior.observed_status == 200
    assert fail_result.checks[0].required_calls[0].observed_count == 0


def test_server_session_starts_and_stops() -> None:
    from realpath.config import ApplicationConfig, RequestConfig
    from realpath.targets import resolve_target

    resolved = resolve_target("realpath.doctor:doctor_probe")
    session = ServerSession(
        ApplicationConfig(factory="realpath.doctor:create_doctor_app"),
        [resolved],
        Path.cwd(),
    )
    session.start()
    pid = session.pid
    port = session.port
    assert pid is not None
    assert port > 0
    response, trace = session.request(RequestConfig(method="GET", path="/probe"))
    assert response.status_code == 200
    assert int(trace["counts"][resolved.ref]) >= 1
    session.stop()
    assert session._proc is None
