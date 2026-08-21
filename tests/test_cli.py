from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAYMENT = ROOT / "tests/fixtures/payment_app"


def _run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "realpath", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )


def test_version() -> None:
    result = _run(["--version"])
    assert result.returncode == 0
    assert "realpath 0.3.0" in result.stdout


def test_pass_exits_zero() -> None:
    result = _run(
        ["verify", "--config", str(PAYMENT / "realpath.secure.yaml")]
    )
    assert result.returncode == 0
    assert "REALPATH STATUS: PASS" in result.stdout


def test_invariant_fail_exits_one() -> None:
    result = _run(
        ["verify", "--config", str(PAYMENT / "realpath.vulnerable.yaml")]
    )
    assert result.returncode == 1
    assert "REALPATH STATUS: FAIL" in result.stdout


def test_bad_config_exits_two() -> None:
    result = _run(["verify", "--config", str(ROOT / "does-not-exist.yaml")])
    assert result.returncode == 2
    assert "Configuration error" in result.stderr
    assert result.stdout == ""


def test_json_output_is_valid() -> None:
    result = _run(
        [
            "verify",
            "--config",
            str(PAYMENT / "realpath.vulnerable.yaml"),
            "--json",
        ]
    )
    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["status"] == "fail"
    assert payload["checks"][0]["behavior"]["observed_status"] == 200
    required = payload["checks"][0]["runtime"]["required_calls"][0]
    assert required["observed_count"] == 0
    assert required["status"] == "fail"


def test_doctor_healthy_exits_zero() -> None:
    result = _run(["doctor"])
    assert result.returncode == 0, result.stdout + result.stderr
    assert "HEALTHY" in result.stdout


def test_missing_command_exits_two() -> None:
    result = _run([])
    assert result.returncode == 2
