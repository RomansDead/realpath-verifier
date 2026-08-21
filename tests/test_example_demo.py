"""End-to-end checks against the included OwnerScope example.

These tests use the public RealPath runner. They must not import the
example from production engine modules — only from this test file.
"""

from __future__ import annotations

from pathlib import Path

from realpath.runner import run_path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/dead_owner_scope"
REQUIRED = "examples.dead_owner_scope.app.owner_scope:OwnerScope.enforce"


def test_vulnerable_example_fails_with_zero_ownerscope_calls() -> None:
    result = run_path(EXAMPLE / "realpath.vulnerable.yaml")
    assert result.status == "fail"
    check = next(item for item in result.checks if item.name == "cross-user-isolation")
    assert check.behavior.expected_status == 403
    assert check.behavior.observed_status == 200
    required = check.required_calls[0]
    assert required.target == REQUIRED
    assert required.observed_count == 0


def test_fixed_example_passes_with_ownerscope_on_the_path() -> None:
    result = run_path(EXAMPLE / "realpath.fixed.yaml")
    assert result.status == "pass"
    check = next(item for item in result.checks if item.name == "cross-user-isolation")
    assert check.behavior.expected_status == 403
    assert check.behavior.observed_status == 403
    required = check.required_calls[0]
    assert required.target == REQUIRED
    assert required.observed_count >= 1
