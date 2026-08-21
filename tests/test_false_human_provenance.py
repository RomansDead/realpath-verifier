"""End-to-end RealPath checks for the false-human-provenance example."""

from __future__ import annotations

from pathlib import Path

from realpath.runner import run_path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/false_human_provenance"
VERIFY = "examples.false_human_provenance.app.human_auth:verify_human_actor"
DEFAULT = "examples.false_human_provenance.app.review:assign_default_human"


def test_vulnerable_realpath_fails() -> None:
    result = run_path(EXAMPLE / "realpath.vulnerable.yaml")
    assert result.status == "fail"
    check = result.checks[0]
    assert check.behavior.expected_status == 403
    assert check.behavior.observed_status == 200
    required = next(item for item in check.required_calls if item.target == VERIFY)
    forbidden = next(item for item in check.forbidden_calls if item.target == DEFAULT)
    assert required.observed_count == 0
    assert forbidden.observed_count >= 1
    assert forbidden.status == "fail"


def test_fixed_realpath_passes() -> None:
    result = run_path(EXAMPLE / "realpath.fixed.yaml")
    assert result.status == "pass"
    check = result.checks[0]
    assert check.behavior.observed_status == 403
    required = next(item for item in check.required_calls if item.target == VERIFY)
    forbidden = next(item for item in check.forbidden_calls if item.target == DEFAULT)
    assert required.observed_count >= 1
    assert forbidden.observed_count == 0
