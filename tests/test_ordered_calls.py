from __future__ import annotations

from pathlib import Path

from realpath.runner import run_path

ORDER = "tests.fixtures.order_app"


def _yaml(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "realpath.yaml"
    path.write_text(body, encoding="utf-8")
    return path


def test_ordered_calls_pass_when_alpha_before_beta(tmp_path: Path) -> None:
    path = _yaml(
        tmp_path,
        f"""
version: 1
application:
  factory: {ORDER}:create_app
checks:
  - name: order
    request:
      path: /forward
    expect:
      status: 200
    runtime:
      ordered_calls:
        - {ORDER}:alpha
        - {ORDER}:beta
""",
    )
    result = run_path(path)
    assert result.status == "pass"
    assert result.checks[0].ordered_calls.status == "pass"
    assert result.checks[0].ordered_calls.steps[0].first_event_index is not None
    assert result.checks[0].ordered_calls.steps[1].first_event_index is not None
    assert (
        result.checks[0].ordered_calls.steps[0].first_event_index
        < result.checks[0].ordered_calls.steps[1].first_event_index
    )


def test_ordered_calls_fail_when_reversed(tmp_path: Path) -> None:
    path = _yaml(
        tmp_path,
        f"""
version: 1
application:
  factory: {ORDER}:create_app
checks:
  - name: order
    request:
      path: /reverse
    expect:
      status: 200
    runtime:
      ordered_calls:
        - {ORDER}:alpha
        - {ORDER}:beta
""",
    )
    result = run_path(path)
    assert result.status == "fail"
    assert result.checks[0].ordered_calls.status == "fail"


def test_ordered_calls_fail_when_later_missing(tmp_path: Path) -> None:
    path = _yaml(
        tmp_path,
        f"""
version: 1
application:
  factory: {ORDER}:create_app
checks:
  - name: order
    request:
      path: /alpha
    expect:
      status: 200
    runtime:
      ordered_calls:
        - {ORDER}:alpha
        - {ORDER}:beta
""",
    )
    result = run_path(path)
    assert result.status == "fail"
    assert result.checks[0].ordered_calls.status == "fail"
