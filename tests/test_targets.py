from __future__ import annotations

from pathlib import Path

import pytest

from realpath.errors import TargetError, TraceError
from realpath.runner import run_path
from realpath.targets import resolve_target
from realpath.tracer import CallTracer

ROOT = Path(__file__).resolve().parents[1]


def test_valid_function_and_method_resolve() -> None:
    from realpath.sentinel import realpath_trace_sentinel

    resolved = resolve_target("realpath.sentinel:realpath_trace_sentinel")
    assert resolved.code is realpath_trace_sentinel.__code__
    method = resolve_target("tests.test_tracer:Marker.ping")
    assert "ping" in method.qualname


def test_missing_target_is_error_not_zero_count(tmp_path: Path) -> None:
    path = tmp_path / "realpath.yaml"
    path.write_text(
        """
version: 1
application:
  factory: realpath.doctor:create_doctor_app
checks:
  - name: bad
    request:
      path: /probe
    expect:
      status: 200
    runtime:
      required_calls:
        - realpath.doctor:DoesNotExist
""",
        encoding="utf-8",
    )
    with pytest.raises(TargetError, match="Could not resolve"):
        run_path(path)


def test_untraceable_builtin_is_error() -> None:
    with pytest.raises(TargetError, match="not a traceable Python callable"):
        resolve_target("builtins:len")


def test_code_object_matching_not_just_strings() -> None:
    resolved = resolve_target("realpath.sentinel:realpath_trace_sentinel")
    from realpath.sentinel import realpath_trace_sentinel

    with CallTracer(watch=[resolved]) as tracer:
        realpath_trace_sentinel()
        assert tracer.count_resolved(resolved) == 1


def test_calibration_failure_is_trace_error() -> None:
    previous = CallTracer.calibration_hook
    CallTracer.calibration_hook = lambda: None
    try:
        with pytest.raises(TraceError, match="calibration failed"):
            with CallTracer():
                pass
    finally:
        CallTracer.calibration_hook = previous
