from __future__ import annotations

from typing import Any

from realpath.config import ExpectConfig, RuntimeConfig
from realpath.models import (
    BehaviorResult,
    CallResult,
    OrderedResult,
    OrderedStep,
)
from realpath.targets import ResolvedTarget
from realpath.tracer import CallTracer, WatchEvent


def _mapping_contains(expected: dict[str, Any], actual: Any) -> bool:
    if not isinstance(actual, dict):
        return False
    for key, value in expected.items():
        if key not in actual:
            return False
        if isinstance(value, dict):
            if not _mapping_contains(value, actual[key]):
                return False
        elif actual[key] != value:
            return False
    return True


def evaluate_behavior(response: Any, expect: ExpectConfig) -> BehaviorResult:
    failures: list[str] = []
    observed_status = int(response.status_code)
    if observed_status != expect.status:
        failures.append(
            f"status: expected {expect.status}, observed {observed_status}"
        )

    if expect.body_contains is not None:
        if expect.body_contains not in response.text:
            failures.append(
                f"body_contains: {expect.body_contains!r} was not found in the response body"
            )

    json_contains = (
        expect.json_body.contains if expect.json_body is not None else None
    )
    if json_contains is not None:
        try:
            payload = response.json()
        except Exception:
            failures.append("json.contains: response body is not valid JSON")
        else:
            if not _mapping_contains(json_contains, payload):
                failures.append(
                    "json.contains: response JSON did not contain the expected values"
                )

    return BehaviorResult(
        expected_status=expect.status,
        observed_status=observed_status,
        status="pass" if not failures else "fail",
        failures=failures,
        json_contains=json_contains,
        body_contains=expect.body_contains,
    )


def _call_result(
    target: str,
    observed: int,
    *,
    expected: str,
    ok: bool,
    resolved: ResolvedTarget | None,
    first: int | None,
    last: int | None,
) -> CallResult:
    return CallResult(
        target=target,
        observed_count=observed,
        status="pass" if ok else "fail",
        expected=expected,
        module=resolved.module if resolved else None,
        qualname=resolved.qualname if resolved else None,
        filename=resolved.filename if resolved else None,
        first_lineno=resolved.first_lineno if resolved else None,
        first_event_index=first,
        last_event_index=last,
    )


def evaluate_runtime(
    tracer: CallTracer,
    runtime: RuntimeConfig,
    resolved: dict[str, ResolvedTarget],
) -> tuple[list[CallResult], list[CallResult]]:
    required: list[CallResult] = []
    for target in runtime.required_calls:
        item = resolved[target]
        observed = tracer.count_resolved(item)
        first, last = tracer.first_last_index(target)
        required.append(
            _call_result(
                target,
                observed,
                expected=">= 1",
                ok=observed >= 1,
                resolved=item,
                first=first,
                last=last,
            )
        )
    forbidden: list[CallResult] = []
    for target in runtime.forbidden_calls:
        item = resolved[target]
        observed = tracer.count_resolved(item)
        first, last = tracer.first_last_index(target)
        forbidden.append(
            _call_result(
                target,
                observed,
                expected="0",
                ok=observed == 0,
                resolved=item,
                first=first,
                last=last,
            )
        )
    return required, forbidden


def evaluate_ordered_calls(
    events: list[WatchEvent],
    ordered: list[str],
) -> OrderedResult:
    if not ordered:
        return OrderedResult(status="pass", reason="")
    cursor = -1
    steps: list[OrderedStep] = []
    for ref in ordered:
        found: int | None = None
        for event in events:
            if event.ref == ref and event.index > cursor:
                found = event.index
                break
        if found is None:
            steps.append(OrderedStep(target=ref, first_event_index=None, status="fail"))
            return OrderedResult(
                status="fail",
                steps=steps,
                reason=f"Expected ordering not observed; {ref} was not seen after the previous step.",
            )
        steps.append(OrderedStep(target=ref, first_event_index=found, status="pass"))
        cursor = found
    return OrderedResult(status="pass", steps=steps, reason="Expected ordering observed.")
