from __future__ import annotations

from pathlib import Path

from realpath.config import load_config
from realpath.runner import run_config, run_path

ROOT = Path(__file__).resolve().parents[1]
PAYMENT = ROOT / "tests/fixtures/payment_app"


def test_secure_payment_app_passes() -> None:
    result = run_path(PAYMENT / "realpath.secure.yaml")
    assert result.status == "pass"
    check = result.checks[0]
    assert check.behavior.observed_status == 200
    assert check.required_calls[0].observed_count >= 1
    assert check.required_calls[0].status == "pass"


def test_vulnerable_payment_app_fails_behavior_and_runtime() -> None:
    result = run_path(PAYMENT / "realpath.vulnerable.yaml")
    assert result.status == "fail"
    check = result.checks[0]
    assert check.behavior.expected_status == 403
    assert check.behavior.observed_status == 200
    required = check.required_calls[0]
    assert required.target.endswith("FraudCheck.evaluate")
    assert required.observed_count == 0
    assert required.status == "fail"
    forbidden = check.forbidden_calls[0]
    assert forbidden.target.endswith("Ledger.charge_unscoped")
    assert forbidden.observed_count >= 1
    assert forbidden.status == "fail"


def test_run_config_uses_loaded_application() -> None:
    config = load_config(PAYMENT / "realpath.secure.yaml")
    result = run_config(config)
    assert result.application == "tests.fixtures.payment_app.app:create_secure_app"
    assert result.status == "pass"
