from __future__ import annotations

from realpath.assertions import evaluate_behavior, evaluate_runtime
from realpath.config import ExpectConfig, JsonExpect, RuntimeConfig
from realpath.targets import resolve_target
from realpath.tracer import CallTracer


def required_target() -> None:
    return None


def forbidden_target() -> None:
    return None


class _Response:
    def __init__(self, status_code: int, text: str = "", payload: object | None = None) -> None:
        self.status_code = status_code
        self.text = text
        self._payload = payload

    def json(self) -> object:
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def _resolved(*names: str) -> dict:
    return {name: resolve_target(name) for name in names}


def test_matching_status_passes() -> None:
    result = evaluate_behavior(_Response(403, "Forbidden"), ExpectConfig(status=403))
    assert result.status == "pass"
    assert result.observed_status == 403


def test_wrong_status_fails() -> None:
    result = evaluate_behavior(_Response(200, "ok"), ExpectConfig(status=403))
    assert result.status == "fail"
    assert result.observed_status == 200


def test_body_contains_and_json_contains() -> None:
    ok = evaluate_behavior(
        _Response(200, "hello Forbidden world", {"owner_id": "alice"}),
        ExpectConfig(
            status=200,
            json_body=JsonExpect(contains={"owner_id": "alice"}),
            body_contains="Forbidden",
        ),
    )
    assert ok.status == "pass"
    bad = evaluate_behavior(
        _Response(200, "hello", {"owner_id": "bob"}),
        ExpectConfig(
            status=200,
            json_body=JsonExpect(contains={"owner_id": "alice"}),
            body_contains="Forbidden",
        ),
    )
    assert bad.status == "fail"


def test_required_call_observed_passes() -> None:
    ref = f"{__name__}:required_target"
    resolved = _resolved(ref)
    with CallTracer(watch=list(resolved.values())) as tracer:
        required_target()
    required, _forbidden = evaluate_runtime(
        tracer,
        RuntimeConfig(required_calls=[ref]),
        resolved,
    )
    assert required[0].status == "pass"
    assert required[0].observed_count == 1


def test_required_call_absent_fails() -> None:
    ref = f"{__name__}:required_target"
    resolved = _resolved(ref)
    with CallTracer(watch=list(resolved.values())) as tracer:
        pass
    required, _forbidden = evaluate_runtime(
        tracer,
        RuntimeConfig(required_calls=[ref]),
        resolved,
    )
    assert required[0].status == "fail"
    assert required[0].observed_count == 0


def test_forbidden_call_absent_passes() -> None:
    req = f"{__name__}:required_target"
    ban = f"{__name__}:forbidden_target"
    resolved = _resolved(req, ban)
    with CallTracer(watch=list(resolved.values())) as tracer:
        required_target()
    _required, forbidden = evaluate_runtime(
        tracer,
        RuntimeConfig(forbidden_calls=[ban]),
        resolved,
    )
    assert forbidden[0].status == "pass"
    assert forbidden[0].observed_count == 0


def test_forbidden_call_observed_fails() -> None:
    ban = f"{__name__}:forbidden_target"
    resolved = _resolved(ban)
    with CallTracer(watch=list(resolved.values())) as tracer:
        forbidden_target()
    _required, forbidden = evaluate_runtime(
        tracer,
        RuntimeConfig(forbidden_calls=[ban]),
        resolved,
    )
    assert forbidden[0].status == "fail"
    assert forbidden[0].observed_count == 1
